"""Shareable static report from a scan (DEV-285): one self-contained HTML or Markdown file.

Built only from the report ``agtoosa scan`` already wrote, which holds redacted, citation-backed findings and never file
contents. The final text is passed through secret redaction once more, every value is HTML-escaped, and there is no
script, remote asset or form, so the file is safe to attach to a ticket or email.
"""

from html import escape
from typing import Any, Dict, List, Mapping, Optional

from agtoosa.core.security import redact_secrets
from agtoosa.workflow import scan_diff as sd
from agtoosa.workflow import scan_report as sr

FORMATS = ("html", "md")
STYLE = ("body{font:15px/1.5 system-ui,sans-serif;max-width:60rem;margin:2rem auto;padding:0 1rem;color:#1b1f24}"
         "table{border-collapse:collapse;width:100%}td,th{border:1px solid #d0d7de;padding:.3rem .5rem;text-align:left;vertical-align:top}"
         "code{background:#f3f4f6;padding:0 .2rem}blockquote{border-left:4px solid #d0d7de;margin:0;padding:0 1rem;color:#57606a}")


def _e(value: Any) -> str:
    return escape(str(value if value is not None else ""), quote=True)


def _code(value: Any) -> str:
    return f"<code>{_e(value)}</code>"


def _table(head: List[str], rows: List[List[str]]) -> str:
    if not rows:
        return "<p>None.</p>"
    cells = "".join(f"<th>{_e(h)}</th>" for h in head)
    body = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    return f"<table><tr>{cells}</tr>{body}</table>"


def _cite(c: Mapping[str, Any]) -> str:
    return _code(c["path"] + (f":{c['line']}" if c.get("line") else ""))


def render_html(report: Mapping[str, Any], diff: Optional[Mapping[str, Any]] = None) -> str:
    s, lang, t = report["summary"], report["languages"], report["tests"]
    src = report["source"]
    out = [f"<h1>Scan report: {_code(src.get('name') or src.get('target'))}</h1>",
           f"<blockquote>{_e(report['untrusted_note'])}</blockquote>",
           f"<p>Target {_code(src.get('target'))}" + (f" at ref {_code(src['ref'])}" if src.get("ref") else "")
           + f", commit {_code(src.get('commit') or 'unknown')}, scanned {_e(report['generated_at'])}.</p>",
           f"<p>{s['files_scanned']} files, {s['nodes']} nodes, {s['edges']} edges; {lang['coverage_pct']}% of files have a parser.</p>"]
    if s.get("truncated"):
        out.append(f"<p><strong>Stopped early</strong> at the {_code(s['truncated'])} limit: this describes only what was read.</p>")
    out.append("<h2>Languages</h2>" + _table(["Language", "Files", "Backend", "Tier"],
               [[_e(r["name"]), str(r["files"]), _e(r["backend"]), _e(r["tier"])] for r in lang["families"]]))
    out.append("<h2>Frameworks and entrypoints</h2>" + _table(["Kind", "Name", "Where"],
               [["framework", _e(f["name"]), ", ".join(_code(c["path"]) for c in f["evidence"])] for f in report["frameworks"]]
               + [["entrypoint", _e(e["kind"]), _code(e["path"])] for e in report["entrypoints"]]))
    out.append(f"<h2>Tests</h2><p>{t['test_files']} test files; {t['untested_source_files']} of {t['source_files_with_symbols']} "
               "source files with code are not reached by any test.</p>" + _table(["File", "Symbols", "Dependents"],
               [[_code(g["path"]), str(g["symbols"]), str(g["files_depending_on_it"])] for g in report["test_gaps"]["gaps"][:15]]))
    out.append("<h2>Dependency cycles</h2>" + _table(["Length", "Symbols", "Files"],
               [[str(c["length"]), ", ".join(_code(m["name"]) for m in c["members"][:6]), ", ".join(_code(p) for p in c["files"][:4])]
                for c in report["cycles"]]))
    out.append("<h2>Most depended-on files</h2>" + _table(["File", "Dependents"],
               [[_code(h["path"]), str(h["files_depending_on_it"])] for h in report["hotspots"]["fan_in"][:10]]))
    d = report["dead_code"]
    out.append("<h2>Dead-code candidates</h2>" + (
        f"<p>{d['candidates']} candidates. {_e(d['note'])}</p>" + _table(["Symbol", "Where", "Confidence"],
        [[_code(z["name"]), _code(f"{z['path']}:{z['line']}"), _e(z["confidence"])] for z in d["top"][:15]])
        if d["analyzed"] else f"<p>Not analysed: {_e(d['reason'])}.</p>"))
    out.append("<h2>Risky files</h2>" + _table(["File", "Score", "Why"],
               [[_code(r["path"]), str(r["score"]), _e("; ".join(r["reasons"]))] for r in report["risky_files"]]))
    out.append("<h2>Suggested spec backlog</h2>" + _table(["ID", "Priority", "Title", "Why", "Cited"],
               [[_e(b["id"]), _e(b["priority"]), _e(b["title"]), _e(b["rationale"]), ", ".join(_cite(c) for c in b["citations"][:3])]
                for b in report["backlog"]]))
    if diff is not None:
        out.append("<h2>Changes since the baseline</h2><pre>" + _e(sd.render_markdown(diff, "Baseline comparison")) + "</pre>")
    title = _e(f"Scan report: {src.get('name') or src.get('target')}")
    return ("<!doctype html>\n<html lang=\"en\"><head><meta charset=\"utf-8\"><meta name=\"viewport\" content=\"width=device-width\">"
            f"<title>{title}</title><style>{STYLE}</style></head><body>\n" + "\n".join(out) + "\n</body></html>\n")


def export_report(report: Mapping[str, Any], fmt: str = "md", diff: Optional[Mapping[str, Any]] = None) -> str:
    """The shareable file as text. Raises ValueError for an unknown format or a report that fails its schema."""
    if fmt not in FORMATS:
        raise ValueError(f"format must be one of {', '.join(FORMATS)}")
    problems = sr.validate_report(report)
    if problems:
        raise ValueError("report failed its schema check: " + "; ".join(problems))
    text = sr.render_markdown(report)
    if diff is not None:
        text += "\n" + sd.render_markdown(diff, "Changes since the baseline")
    if fmt == "html":
        text = render_html(report, diff)
    return redact_secrets(text)
