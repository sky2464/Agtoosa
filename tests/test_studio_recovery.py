"""Run the Studio risk radar handlers against controlled fetch responses."""

import json
from pathlib import Path
import shutil
import subprocess

import pytest


pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs node")
RADAR = Path(__file__).resolve().parents[1] / "agtoosa/graph/web/js/radar_view.js"
HARNESS = """
const window = {}, row = {style: {}}, calls = [], messages = [];
const document = {querySelectorAll: () => [], getElementById: id => id === 'dead-row-id' ? row : {}};
const topHubsData = [], cycleData = [], decouplerData = {}, deadCodeData = {}, graphData = {nodes: []};
const spectralData = {}, curvatureData = {}, STUDIO_TOKEN_NOTICE = 'token required';
const confirm = () => true, showToast = msg => messages.push(msg);
let mode;
async function studioFetch(url, options) {
    calls.push([url, JSON.parse(options.body)]);
    if (mode === 'offline') throw Error();
    return {ok: typeof mode === 'string', status: mode, json: async () => {
        if (mode === 'lost') throw Error();
        return {status: mode, backup_id: 'save1', tests: 'passed', error: 'blocked'};
    }};
}
"""
RUN = """
(async () => {
    const [action, modes] = JSON.parse(process.argv[1]);
    const results = [];
    for (mode of modes) {
        if (action === 'prune') await window.triggerStudioPrune('id', 'shop.py', 'old', 3, 5);
        else await window.triggerStudioDecouple('ShopInterface', 'class%20ShopInterface');
        results.push({msg: messages.at(-1), style: {...row.style}});
    }
    console.log(JSON.stringify({results, calls, messages}));
})();
"""


def run(action, modes):
    result = subprocess.run(["node", "-e", HARNESS + RADAR.read_text(encoding="utf-8") + RUN,
                             json.dumps([action, modes])], check=True, capture_output=True,
                            encoding="utf-8", timeout=15)
    return json.loads(result.stdout)


@pytest.mark.parametrize("action,target", [("prune", "shop.py:L3"), ("decouple", "ShopInterface")])
def test_scope_on_failure(action, target):
    # DEV-373 AC-2
    modes = ["offline", 500, 401, 409, "rolled_back_on_failure", "noop"]
    out = run(action, modes)
    assert len(out["calls"]) == len(modes)
    assert "--apply" not in " ".join(out["messages"])
    for item in out["results"]:
        assert target in item["msg"] and "save1" not in item["msg"]
        assert not item["style"]
    assert "token required" in out["results"][2]["msg"]


@pytest.mark.parametrize("action", ["prune", "decouple"])
def test_lost_response_then_explicit_recovery(action):
    # DEV-373 AC-3
    out = run(action, ["lost", "applied"])
    lost, recovered = out["results"]
    assert "check" in lost["msg"].lower() and "--apply" not in lost["msg"]
    assert not lost["style"] and "save1" in recovered["msg"]
    assert len(out["calls"]) == 2 and out["calls"][0] == out["calls"][1]
    url, payload = out["calls"][0]
    assert url == f"/api/refactor/{action}"
    if action == "prune":
        assert payload == {"node_id": "id", "path": "shop.py", "name": "old", "start_line": 3, "end_line": 5}
        assert "old" in lost["msg"] and "shop.py:L3" in lost["msg"]
    else:
        assert payload == {"proposed_interface_name": "ShopInterface", "generated_code_stub": "class ShopInterface"}
        assert "ShopInterface" in lost["msg"]
    assert bool(recovered["style"]) == (action == "prune")
