"""DEV-324 Task 5.1: retrieval benchmark on a 10-question synthetic fixture, with no network."""

import json
import socket
import sys
from pathlib import Path

import pytest

repo_root = Path(__file__).resolve().parent.parent
if str(repo_root) not in sys.path:
    sys.path.insert(0, str(repo_root))

from agtoosa.benchmark import retrieval_bench as rb


@pytest.fixture(autouse=True)
def no_sockets(monkeypatch):
    """DEV-324 AC-5: any socket opened during these tests fails them."""
    def guard(*a, **k):
        raise AssertionError("a socket was opened")
    monkeypatch.setattr(socket, "socket", guard)
    monkeypatch.setattr(socket, "create_connection", guard)


TOPICS = ["piano", "garden", "marathon", "painting", "sailing", "chess", "baking", "hiking", "violin", "pottery"]


def _locomo_fixture(path: Path) -> Path:
    turns = [{"speaker": "Ann", "dia_id": f"D1:{i + 1}", "text": f"I started {t} lessons last spring"}
             for i, t in enumerate(TOPICS)]
    turns.append({"speaker": "Bob", "dia_id": "D1:11", "text": "That sounds lovely, tell me more"})
    qa = [{"question": f"When did Ann start {t}?", "answer": "last spring", "evidence": [f"D1:{i + 1}"],
           "category": 2} for i, t in enumerate(TOPICS)]
    # Two questions BM25 cannot place at rank 1 (no shared content words) give a known recall below 1 at k=1.
    qa[8] = {"question": "Which string instrument?", "answer": "violin", "evidence": ["D1:9"], "category": 1}
    qa[9] = {"question": "What craft with clay?", "answer": "pottery", "evidence": ["D1:10"], "category": 1}
    qa.append({"question": "adversarial", "adversarial_answer": "x", "evidence": ["D1:1"], "category": 5})
    data = [{"sample_id": "conv-1", "conversation": {"speaker_a": "Ann", "speaker_b": "Bob", "session_1": turns},
             "qa": qa}]
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def test_ac1_ac5_recall_at_k_on_fixture(tmp_path):
    """DEV-324 AC-1 AC-5: known recall on 10 questions, fixed seed, hash recorded."""
    f = _locomo_fixture(tmp_path / "locomo10.json")
    rep = rb.run("locomo", 1, tmp_path, path=f)
    assert rep["n"] == 10 and rep["seed"] == 42
    assert rep["recall_at_k"] == 0.8  # 8 of 10 found at rank 1
    assert rep["dataset_sha256"] == rb.sha256_file(f)
    assert rb.run("locomo", 11, tmp_path, path=f)["recall_at_k"] == 1.0
    assert rb.run("locomo", 1, tmp_path, path=f) == rep  # deterministic


def test_ac1_sampling_is_seeded(tmp_path):
    """DEV-324 AC-1"""
    f = _locomo_fixture(tmp_path / "locomo10.json")
    a = rb.run("locomo", 3, tmp_path, n=5, seed=7, path=f)
    b = rb.run("locomo", 3, tmp_path, n=5, seed=7, path=f)
    assert [p["qid"] for p in a["per_question"]] == [p["qid"] for p in b["per_question"]]
    assert a["n"] == 5


def test_ac1_fetch_uses_cache_and_enforces_pin(tmp_path):
    """DEV-324 AC-1 AC-5: injected downloader, pinned hash, no socket."""
    src = _locomo_fixture(tmp_path / "src.json")
    calls = []

    def fake_download(url, dest):
        calls.append(url)
        dest.write_bytes(src.read_bytes())

    pin = rb.sha256_file(src)
    path, digest = rb.fetch_dataset("locomo", tmp_path / "cache", download=fake_download, pin=pin)
    assert digest == pin and len(calls) == 1
    rb.fetch_dataset("locomo", tmp_path / "cache", download=fake_download, pin=pin)
    assert len(calls) == 1  # served from cache
    with pytest.raises(rb.BenchmarkError, match="does not match the pinned"):
        rb.fetch_dataset("locomo", tmp_path / "cache", download=fake_download)  # real pin differs


def test_longmemeval_loader_session_level(tmp_path):
    """DEV-324 AC-1"""
    data = [{"question_id": f"q{i}", "question": f"What about {t}?", "answer": t,
             "haystack_session_ids": [f"s{i}", "noise"],
             "haystack_sessions": [[{"role": "user", "content": f"I love {t}"}],
                                   [{"role": "user", "content": "weather is nice"}]],
             "answer_session_ids": [f"s{i}"]} for i, t in enumerate(TOPICS)]
    data.append({**data[0], "question_id": "q0_abs"})
    f = tmp_path / "lme.json"
    f.write_text(json.dumps(data), encoding="utf-8")
    rep = rb.run("longmemeval", 1, tmp_path, path=f)
    assert rep["n"] == 10 and rep["recall_at_k"] == 1.0 and rep["granularity"] == "session"


def test_ac2_kappa_math_and_floor(tmp_path):
    """DEV-324 AC-2: kappa = (p_o - p_e)/(1 - p_e); run fails below 0.6."""
    a = [True, True, False, False, True, False, True, False, True, True]
    b = [True, False, False, False, True, False, True, True, True, True]
    p_o = 8 / 10
    p_e = 0.6 * 0.6 + 0.4 * 0.4
    assert rb.cohens_kappa(a, b) == pytest.approx((p_o - p_e) / (1 - p_e))
    f = _locomo_fixture(tmp_path / "locomo10.json")
    qids = [p["qid"] for p in rb.run("locomo", 1, tmp_path, path=f)["per_question"]]
    good = {q: {"judge_a": x, "judge_b": x} for q, x in zip(qids, a)}
    rep = rb.run("locomo", 1, tmp_path, path=f, judgments=good)
    assert rep["qa"]["kappa"] == 1.0 and rep["qa"]["accuracy"] == 0.6 and rep["passed"]
    bad = {q: {"judge_a": x, "judge_b": not x} for q, x in zip(qids, a)}
    rep = rb.run("locomo", 1, tmp_path, path=f, judgments=bad)
    assert rep["qa"]["kappa"] < 0.6 and rep["passed"] is False


def test_ac2_cli_fails_when_kappa_low(tmp_path, capsys):
    """DEV-324 AC-2"""
    from agtoosa.cli.main import main
    f = _locomo_fixture(tmp_path / "locomo10.json")
    qids = [p["qid"] for p in rb.run("locomo", 1, tmp_path, path=f)["per_question"]]
    j = tmp_path / "j.json"
    j.write_text(json.dumps({q: {"judge_a": i % 2 == 0, "judge_b": i % 2 == 1} for i, q in enumerate(qids)}), encoding="utf-8")
    out = tmp_path / "out"
    rc = main(["benchmark", "retrieval", "--dataset", "locomo", "--k", "1", "--path", str(f),
               "--judgments", str(j), "--output", str(out)])
    assert rc == 1 and "kappa" in capsys.readouterr().out
    rc = main(["benchmark", "retrieval", "--dataset", "locomo", "--k", "1", "--path", str(f), "--output", str(out)])
    assert rc == 0 and (out / "locomo-k1.json").is_file()


def test_errors_are_explicit(tmp_path):
    with pytest.raises(rb.BenchmarkError):
        rb.run("nope", 10, tmp_path)
    with pytest.raises(rb.BenchmarkError):
        rb.recall_at_k(["a"], [], 1)
