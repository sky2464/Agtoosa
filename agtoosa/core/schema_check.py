"""One stdlib JSON-schema checker for every file format Agtoosa publishes (DEV-335).

The schemas live beside this module in ``contracts/`` and ship with the package. Only the keywords in ``KEYWORDS``
are supported; a test refuses a shipped schema that uses another one, so nothing is silently ignored. Messages name
the schema file and the field, never the value, because an artifact can quote text a person did not mean to print.
"""

import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional, Tuple

from agtoosa.core.security import redact_secrets

CONTRACT_DIR = Path(__file__).resolve().parent / "contracts"
CORPUS_PATH = Path(__file__).resolve().parent / "scenarios" / "corpus-v1.json"
SUFFIX = "-v1.schema.json"
MAX_BYTES = 5 * 1024 * 1024
MAX_DEPTH = 64

KEYWORDS = {"type", "enum", "const", "required", "properties", "additionalProperties", "items", "minItems", "minimum",
            "minLength", "pattern", "$ref", "$defs"}
ANNOTATIONS = {"$schema", "$id", "title", "description"}

_JSON_TYPES = {"object": dict, "array": list, "string": str, "integer": int, "number": (int, float),
               "boolean": bool, "null": type(None)}
_DEPTH_TOKENS = re.compile(r'\\.|["\[\]{}]', re.S)


class SchemaError(ValueError):
    """A value does not match its schema."""


class ArtifactError(ValueError):
    """A file cannot be read as an artifact: missing, not JSON, too large, too deep or of an unknown format."""


def _is_type(value: Any, name: str) -> bool:
    if name in ("integer", "number") and isinstance(value, bool):
        return False
    return isinstance(value, _JSON_TYPES[name])


def _same(value: Any, wanted: Any) -> bool:
    """Equality without Python's ``True == 1``."""
    return value == wanted and isinstance(value, bool) == isinstance(wanted, bool)


def _field(key: str) -> str:
    """A key made safe for one line of output; an unexpected key is untrusted text."""
    return ascii(redact_secrets(key))[:80]


def _resolve(ref: str, base: Dict[str, Any]) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """The schema a ``$ref`` names, with the document its own refs start from: ``#/$defs/x`` or a sibling contract."""
    if ref.startswith("#/$defs/"):
        return base["$defs"][ref[len("#/$defs/"):]], base
    other = contract_schema(ref[: -len(SUFFIX)])
    return other, other


def verify_value(value: Any, schema: Dict[str, Any], where: str, base: Optional[Dict[str, Any]] = None) -> None:
    """Raise ``SchemaError`` naming the first field of ``value`` that does not match ``schema``."""
    base = schema if base is None else base
    if "$ref" in schema:
        target, target_base = _resolve(schema["$ref"], base)
        verify_value(value, target, where, target_base)
    types = schema.get("type")
    if types:
        allowed = types if isinstance(types, list) else [types]
        if not any(_is_type(value, t) for t in allowed):
            raise SchemaError(f"{where}: expected {'/'.join(allowed)}")
    if "const" in schema and not _same(value, schema["const"]):
        raise SchemaError(f"{where}: expected {json.dumps(schema['const'])}")
    if "enum" in schema and not any(_same(value, option) for option in schema["enum"]):
        raise SchemaError(f"{where}: expected one of {', '.join(map(str, schema['enum']))}")
    if "minimum" in schema and isinstance(value, (int, float)) and value < schema["minimum"]:
        raise SchemaError(f"{where}: below minimum {schema['minimum']}")
    if isinstance(value, str):
        if len(value) < schema.get("minLength", 0):
            raise SchemaError(f"{where}: shorter than {schema['minLength']} character(s)")
        if "pattern" in schema and not re.search(schema["pattern"], value):
            raise SchemaError(f"{where}: does not match {schema['pattern']}")
    if isinstance(value, dict):
        for at, item, sub in _members(value, schema, where):
            verify_value(item, sub, at, base)
    if isinstance(value, list):
        if len(value) < schema.get("minItems", 0):
            raise SchemaError(f"{where}: needs at least {schema['minItems']} item(s)")
        if "items" in schema:
            for i, item in enumerate(value):
                verify_value(item, schema["items"], f"{where}[{i}]", base)


def _members(value: Dict[str, Any], schema: Dict[str, Any], where: str) -> List[Tuple[str, Any, Dict[str, Any]]]:
    """The fields of an object still to be verified, after its required and unexpected keys were looked at."""
    for key in schema.get("required", []):
        if key not in value:
            raise SchemaError(f"{where}: missing '{key}'")
    known = schema.get("properties", {})
    found = [(f"{where}.{key}", value[key], sub) for key, sub in known.items() if key in value]
    extra = schema.get("additionalProperties", True)
    if extra is True:
        return found
    for key, item in value.items():
        if key in known:
            continue
        if extra is False:
            raise SchemaError(f"{where}: unexpected {_field(key)}")
        found.append((f"{where}[{_field(key)}]", item, extra))
    return found


# --- the published contracts ----------------------------------------------------------------------

def contract_names() -> List[str]:
    return sorted(p.name[: -len(SUFFIX)] for p in CONTRACT_DIR.glob(f"*{SUFFIX}"))


@lru_cache(maxsize=None)
def contract_schema(name: str) -> Dict[str, Any]:
    if name not in contract_names():
        raise ArtifactError(f"no contract named {_field(name)}; expected one of {', '.join(contract_names())}")
    return json.loads((CONTRACT_DIR / f"{name}{SUFFIX}").read_text(encoding="utf-8"))


def require_contract(name: str, doc: Any) -> None:
    """Raise ``SchemaError`` with the schema path and the field when ``doc`` breaks the contract."""
    schema = contract_schema(name)
    try:
        verify_value(doc, schema, "$")
    except SchemaError as exc:
        raise SchemaError(f"contracts/{name}{SUFFIX}: {exc}") from None


def guess_contract(doc: Any) -> Optional[str]:
    """The contract a document mostly has the fields of; None when nothing or more than one fits."""
    if not isinstance(doc, dict):
        return None
    scores = []
    for name in contract_names():
        schema = contract_schema(name)
        wanted = [k for k in schema["required"] if k != "version"]  # every second format has a version
        present = sum(k in doc for k in wanted)
        known = sum(k in doc for k in schema["properties"])
        if present * 2 > len(wanted) and known * 2 > len(doc):
            scores.append((present / len(wanted), known, name))
    scores.sort(reverse=True)
    if not scores or (len(scores) > 1 and scores[0][:2] == scores[1][:2]):
        return None
    return scores[0][2]


# --- reading a file someone else may have written --------------------------------------------------

def nesting_depth(text: str) -> int:
    """How deep the brackets go, without parsing: a parser would recurse on exactly the input this refuses."""
    depth = deepest = 0
    quoted = False
    for match in _DEPTH_TOKENS.finditer(text):
        token = match.group()
        if token == '"':
            quoted = not quoted
        elif quoted or token[0] == "\\":
            continue
        elif token in "[{":
            depth += 1
            deepest = max(deepest, depth)
        else:
            depth -= 1
    return deepest


def read_artifact(path: Path) -> Any:
    """Parse a JSON file within the size and depth limits."""
    if not path.is_file():
        raise ArtifactError("not a file")
    with path.open("rb") as fh:
        data = fh.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ArtifactError(f"larger than {MAX_BYTES // 1024 // 1024} MB")
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        raise ArtifactError("not UTF-8 text") from None
    if nesting_depth(text) > MAX_DEPTH:
        raise ArtifactError(f"nested deeper than {MAX_DEPTH} levels")
    try:
        return json.loads(text)
    except ValueError as exc:
        where = f" (line {exc.lineno})" if isinstance(exc, json.JSONDecodeError) else ""
        raise ArtifactError(f"not valid JSON{where}") from None


def schema_nodes(schema: Dict[str, Any]) -> Iterator[Dict[str, Any]]:
    """Every schema object inside a schema, for the test that no shipped one uses an unsupported keyword."""
    yield schema
    children = list(schema.get("properties", {}).values()) + list(schema.get("$defs", {}).values())
    children += [schema[k] for k in ("items", "additionalProperties") if isinstance(schema.get(k), dict)]
    for child in children:
        yield from schema_nodes(child)
