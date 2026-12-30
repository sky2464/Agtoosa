"""DEV-320 AC-4: mixins produce EXTRACTED mixes_in edges; inherits edges are kept."""

import sys
import tempfile
from pathlib import Path

repo_root = Path(__file__).resolve().parent.parent
if str(repo_root) not in sys.path:
    sys.path.insert(0, str(repo_root))

from agtoosa.core.model import EdgeType
from agtoosa.parser.python_parser import PythonASTParser as PythonParser
from agtoosa.parser.js_ts_parser import JavaScriptTypeScriptParser as JsTsParser
from agtoosa.parser.polyglot_parser import PolyglotParser


def _parse(parser, name, text):
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        f = root / name
        f.write_text(text, encoding="utf-8")
        return parser.parse(f, root)


def _mixins(edges):
    return {(e.source_id, e.target_id) for e in edges if e.edge_type == EdgeType.MIXES_IN
            and e.provenance == "extracted"}


def test_python_mixin_base():
    _, edges = _parse(PythonParser(), "m.py", "class View(LoggingMixin, Base):\n    pass\n\nclass Plain(Base):\n    pass\n")
    assert _mixins(edges) == {("class:m.py:View", "type:LoggingMixin")}
    assert any(e.edge_type == EdgeType.INHERITS and e.target_id == "type:Base" for e in edges)


def test_ruby_include_extend():
    src = "class Account < Base\n  include Comparable\n  extend Forwardable, Enumerable\n  # include Ghost\n  def name; end\nend\n"
    nodes, edges = _parse(PolyglotParser(), "a.rb", src)
    assert _mixins(edges) == {("class:a.rb:Account", "type:Comparable"),
                              ("class:a.rb:Account", "type:Forwardable"),
                              ("class:a.rb:Account", "type:Enumerable")}
    assert any(n.name == "name" for n in nodes)


def test_js_object_assign_prototype():
    src = "class Widget {}\nObject.assign(Widget.prototype, Eventful, Sizable);\nObject.assign(target, other);\n"
    _, edges = _parse(JsTsParser(), "w.js", src)
    assert _mixins(edges) == {("class:w.js:Widget", "type:Eventful"), ("class:w.js:Widget", "type:Sizable")}
