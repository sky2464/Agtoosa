"""DEV-321 Task 2.2: keyframe sections and the MCP caption round-trip."""

import json
import sys
import types
from pathlib import Path

import pytest

repo_root = Path(__file__).resolve().parent.parent
if str(repo_root) not in sys.path:
    sys.path.insert(0, str(repo_root))

from agtoosa.parser.multimodal import derived
from agtoosa.parser.multimodal.office_reader import ContentSection


def _image(root: Path, name="diagram.png", data=b"\x89PNG fake"):
    p = root / name
    p.write_bytes(data)
    return p


def test_keyframe_times_and_args():
    assert derived.keyframe_times(65) == [0.0, 30.0, 60.0]
    args = derived.keyframe_args("/bin/ffmpeg", Path("v.mp4"), Path("/tmp/k"))
    assert args[0] == "/bin/ffmpeg" and "fps=1/30" in args and isinstance(args, list)


def test_keyframe_sections_cite_timestamps(tmp_path):
    def fake_run(args, **kw):
        assert kw["shell"] is False
        for i in range(1, 3):
            (Path(args[-1]).parent / f"frame_{i:05d}.png").write_bytes(b"x")
        return types.SimpleNamespace(returncode=0)

    frames = derived.extract_keyframes("/bin/ffmpeg", tmp_path / "v.mp4", tmp_path / "k", run=fake_run)
    secs = derived.keyframe_sections("v.mp4", frames, ContentSection)
    assert [s.citation for s in secs] == ["v.mp4#t=0.0", "v.mp4#t=30.0"]


def test_ac3_ac4_caption_round_trip_inferred_and_redacted(tmp_path):
    """DEV-321 AC-3 AC-4"""
    _image(tmp_path)
    store = derived.CaptionStore(tmp_path)
    req = store.request("diagram.png")
    assert req["prompt"] and req["path"] == "diagram.png"
    secret = "AKIA" + "ABCDEFGHIJKLMNOP"
    rec = store.submit(req["request_id"], f"Architecture diagram; key {secret} on a label", model="claude")
    assert rec["provenance"]["provider"] == "assistant"
    assert rec["evidence"] == "inferred"
    assert secret not in rec["caption"]
    nodes, edges = derived.caption_graph_records(rec)
    assert nodes[0].metadata["evidence"] == "inferred"
    assert all(e.provenance == "inferred" for e in edges)
    assert secret not in (nodes[0].docstring or "")
    with pytest.raises(ValueError):
        store.submit(req["request_id"], "again")  # one answer per request


def test_caption_rejects_paths_outside_workspace_and_changed_images(tmp_path):
    ws = tmp_path / "ws"
    ws.mkdir()
    _image(tmp_path, "outside.png")
    store = derived.CaptionStore(ws)
    with pytest.raises(ValueError):
        store.request("../outside.png")
    img = _image(ws)
    req = store.request("diagram.png")
    img.write_bytes(b"changed")
    with pytest.raises(ValueError):
        store.submit(req["request_id"], "a caption")


def test_ac3_mcp_caption_tools_round_trip(tmp_path):
    """DEV-321 AC-3"""
    from agtoosa.mcp.server import MCPServer
    _image(tmp_path)
    server = MCPServer(tmp_path, db_path=tmp_path / "g.db")
    server._refresh_before_read = lambda: None
    names = {t["name"] for t in server.get_tool_definitions()}
    assert {"agtoosa_caption_request", "agtoosa_caption_submit"} <= names
    req = json.loads(server.handle_tool_call("agtoosa_caption_request", {"path": "diagram.png"}))
    out = json.loads(server.handle_tool_call("agtoosa_caption_submit",
                                             {"request_id": req["request_id"], "caption": "A box diagram"}))
    node = server.store.get_node(out["node_id"])
    assert node is not None and node["metadata"]["evidence"] == "inferred"
    ro = MCPServer(tmp_path, db_path=tmp_path / "g.db", read_only=True)
    assert "agtoosa_caption_submit" not in {t["name"] for t in ro.get_tool_definitions()}
