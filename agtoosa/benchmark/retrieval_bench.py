"""Reproducible retrieval-quality benchmark on public memory datasets (DEV-324).

Datasets (downloaded on demand into a cache, never vendored, pinned by sha256):

* ``locomo``      LoCoMo (snap-research/locomo, ``locomo10.json``). Corpus = the dialogue turns of
                  one conversation; relevant = the question's ``evidence`` turn ids. Adversarial
                  questions (category 5, no answer) are excluded. Default sample n=300.
* ``longmemeval`` LongMemEval-S (cleaned). Corpus = the question's haystack sessions; relevant =
                  ``answer_session_ids``. Abstention questions (``_abs``) are excluded. Default n=50.

Retriever: stdlib lexical BM25 (k1=1.5, b=0.75) over lowercased alphanumeric tokens; no model.

Metrics:

* recall@k = |relevant within top k| / |relevant|, averaged over questions.
* QA mode (optional): answers are judged outside the engine by two judges. Accuracy uses judge A;
  agreement and Cohen's kappa = (p_o - p_e) / (1 - p_e) are reported, and the run fails when
  kappa < 0.6. The engine never calls a model.
"""

from __future__ import annotations

import hashlib
import json
import math
import random
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence

REPORT_VERSION = 1
DEFAULT_SEED = 42
KAPPA_FLOOR = 0.6
RETRIEVER = "bm25-stdlib(k1=1.5,b=0.75)"


@dataclass(frozen=True)
class DatasetSpec:
    name: str
    url: str
    filename: str
    sha256: str
    default_n: int
    granularity: str


DATASETS: Dict[str, DatasetSpec] = {
    "locomo": DatasetSpec(
        "locomo", "https://raw.githubusercontent.com/snap-research/locomo/main/data/locomo10.json",
        "locomo10.json", "79fa87e90f04081343b8c8debecb80a9a6842b76a7aa537dc9fdf651ea698ff4", 300, "turn"),
    "longmemeval": DatasetSpec(
        "longmemeval",
        "https://huggingface.co/datasets/xiaowu0162/longmemeval-cleaned/resolve/main/longmemeval_s_cleaned.json",
        "longmemeval_s_cleaned.json", "d6f21ea9d60a0d56f34a05b609c79c88a451d2ae03597821ea3d5a9678c3a442", 50, "session"),
}


class BenchmarkError(RuntimeError):
    pass


@dataclass
class Question:
    qid: str
    question: str
    answer: str
    corpus: List[Dict[str, str]]  # [{"doc_id", "text"}]
    relevant: List[str]


# --- datasets -------------------------------------------------------------------------------

def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with Path(path).open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def fetch_dataset(name: str, cache_dir: Path, download: Callable[[str, Path], None] | None = None,
                  pin: Optional[str] = None) -> tuple[Path, str]:
    """Return ``(path, sha256)`` for a cached dataset, downloading it once if missing.

    The file's hash must equal the pin. ``download`` is injectable so tests never open a socket.
    """
    spec = DATASETS.get(name)
    if spec is None:
        raise BenchmarkError(f"unknown dataset '{name}'; expected one of {', '.join(DATASETS)}")
    cache_dir = Path(cache_dir)
    path = cache_dir / spec.filename
    if not path.is_file():
        cache_dir.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(path.suffix + ".part")
        (download or _urllib_download)(spec.url, tmp)
        tmp.replace(path)
    digest = sha256_file(path)
    expected = pin if pin is not None else spec.sha256
    if expected and digest != expected:
        raise BenchmarkError(f"{name} dataset hash {digest[:12]}… does not match the pinned {expected[:12]}…; "
                             f"delete {path} to download again")
    return path, digest


def _urllib_download(url: str, dest: Path) -> None:  # pragma: no cover - network
    import urllib.request
    if not url.startswith("https://"):
        raise BenchmarkError("dataset URLs must be https")
    with urllib.request.urlopen(url, timeout=120) as resp, dest.open("wb") as out:  # noqa: S310 - pinned https
        while True:
            chunk = resp.read(1 << 20)
            if not chunk:
                break
            out.write(chunk)


def load_locomo(path: Path) -> List[Question]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    out: List[Question] = []
    for conv in data:
        c = conv["conversation"]
        corpus = []
        for key in sorted((k for k in c if re.fullmatch(r"session_\d+", k)), key=lambda k: int(k.split("_")[1])):
            for turn in c[key] or []:
                text = f"{turn.get('speaker', '')}: {turn.get('text', '')}"
                if turn.get("blip_caption"):
                    text += f" [image: {turn['blip_caption']}]"
                corpus.append({"doc_id": turn["dia_id"], "text": text})
        ids = {d["doc_id"] for d in corpus}
        for i, qa in enumerate(conv.get("qa", [])):
            if qa.get("category") == 5 or "answer" not in qa:
                continue
            relevant = sorted({e.strip() for ev in qa.get("evidence", []) for e in str(ev).split(";") if e.strip() in ids})
            if not relevant:
                continue
            out.append(Question(f"{conv['sample_id']}:{i}", qa["question"], str(qa["answer"]), corpus, relevant))
    return out


def load_longmemeval(path: Path) -> List[Question]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    out: List[Question] = []
    for item in data:
        qid = str(item["question_id"])
        if qid.endswith("_abs"):
            continue
        corpus = []
        for sid, session in zip(item["haystack_session_ids"], item["haystack_sessions"]):
            corpus.append({"doc_id": str(sid), "text": "\n".join(f"{t.get('role', '')}: {t.get('content', '')}"
                                                                  for t in session)})
        relevant = sorted(set(map(str, item.get("answer_session_ids", []))) & {d["doc_id"] for d in corpus})
        if relevant:
            out.append(Question(qid, item["question"], str(item.get("answer", "")), corpus, relevant))
    return out


LOADERS: Dict[str, Callable[[Path], List[Question]]] = {"locomo": load_locomo, "longmemeval": load_longmemeval}


# --- retrieval and metrics ------------------------------------------------------------------

_TOKEN = re.compile(r"[a-z0-9]+")


def tokenize(text: str) -> List[str]:
    return _TOKEN.findall(text.lower())


class BM25:
    def __init__(self, docs: Sequence[Dict[str, str]], k1: float = 1.5, b: float = 0.75):
        self.ids = [d["doc_id"] for d in docs]
        self.tfs = [Counter(tokenize(d["text"])) for d in docs]
        self.lens = [sum(tf.values()) for tf in self.tfs]
        self.avg = (sum(self.lens) / len(self.lens)) if self.lens else 0.0
        df: Counter = Counter()
        for tf in self.tfs:
            df.update(tf.keys())
        n = len(docs)
        self.idf = {t: math.log(1 + (n - f + 0.5) / (f + 0.5)) for t, f in df.items()}
        self.k1, self.b = k1, b

    def rank(self, query: str) -> List[str]:
        q = [t for t in tokenize(query) if t in self.idf]
        scored = []
        for i, tf in enumerate(self.tfs):
            s = 0.0
            norm = self.k1 * (1 - self.b + self.b * self.lens[i] / (self.avg or 1.0))
            for t in q:
                f = tf.get(t, 0)
                if f:
                    s += self.idf[t] * f * (self.k1 + 1) / (f + norm)
            scored.append((-s, i))
        scored.sort()
        return [self.ids[i] for _, i in scored]


def recall_at_k(ranked: Sequence[str], relevant: Sequence[str], k: int) -> float:
    rel = set(relevant)
    if not rel:
        raise BenchmarkError("recall@k is undefined without relevant items")
    return len(rel & set(ranked[:k])) / len(rel)


def cohens_kappa(a: Sequence[bool], b: Sequence[bool]) -> float:
    """kappa = (p_o - p_e) / (1 - p_e) for two binary raters; 1.0 when both are constant and agree."""
    if len(a) != len(b) or not a:
        raise BenchmarkError("kappa needs two equally long, non-empty judgment lists")
    n = len(a)
    p_o = sum(1 for x, y in zip(a, b) if x == y) / n
    pa, pb = sum(a) / n, sum(b) / n
    p_e = pa * pb + (1 - pa) * (1 - pb)
    if p_e == 1.0:
        return 1.0 if p_o == 1.0 else 0.0
    return (p_o - p_e) / (1 - p_e)


def sample_questions(questions: List[Question], n: Optional[int], seed: int) -> List[Question]:
    ordered = sorted(questions, key=lambda q: q.qid)
    if n is None or n >= len(ordered):
        return ordered
    return sorted(random.Random(seed).sample(ordered, n), key=lambda q: q.qid)


def qa_scores(judgments: Dict[str, Dict[str, Any]], qids: Sequence[str]) -> Dict[str, Any]:
    """Accuracy, agreement and kappa from two external judges; ``passed`` is False when kappa < 0.6."""
    missing = [q for q in qids if q not in judgments]
    if missing:
        raise BenchmarkError(f"judgments missing for {len(missing)} question(s), e.g. {missing[0]}")
    a = [bool(judgments[q]["judge_a"]) for q in qids]
    b = [bool(judgments[q]["judge_b"]) for q in qids]
    kappa = cohens_kappa(a, b)
    return {"accuracy": round(sum(a) / len(a), 4),
            "judge_agreement": round(sum(1 for x, y in zip(a, b) if x == y) / len(a), 4),
            "kappa": round(kappa, 4), "kappa_floor": KAPPA_FLOOR, "passed": kappa >= KAPPA_FLOOR}


def run(dataset: str, k: int, cache_dir: Path, n: Optional[int] = None, seed: int = DEFAULT_SEED,
        judgments: Optional[Dict[str, Dict[str, Any]]] = None, download=None, pin: Optional[str] = None,
        path: Optional[Path] = None) -> Dict[str, Any]:
    """Run the benchmark and return the report. ``path`` skips fetching (tests, local copies)."""
    if k < 1:
        raise BenchmarkError("k must be at least 1")
    spec = DATASETS.get(dataset)
    if spec is None:
        raise BenchmarkError(f"unknown dataset '{dataset}'; expected one of {', '.join(DATASETS)}")
    if path is None:
        path, digest = fetch_dataset(dataset, cache_dir, download=download, pin=pin)
    else:
        digest = sha256_file(path)
        if pin and digest != pin:
            raise BenchmarkError("dataset hash does not match the pin")
    questions = sample_questions(LOADERS[dataset](path), spec.default_n if n is None else n, seed)
    if not questions:
        raise BenchmarkError("no scorable questions in the dataset")
    per_q = []
    index_cache: Dict[int, BM25] = {}
    for q in questions:
        key = id(q.corpus)
        index = index_cache.get(key)
        if index is None:
            index = index_cache[key] = BM25(q.corpus)
        ranked = index.rank(q.question)
        per_q.append({"qid": q.qid, "recall": recall_at_k(ranked, q.relevant, k), "relevant": len(q.relevant),
                      "corpus": len(q.corpus)})
    report: Dict[str, Any] = {
        "report_version": REPORT_VERSION,
        "dataset": dataset,
        "dataset_sha256": digest,
        "dataset_url": spec.url,
        "granularity": spec.granularity,
        "retriever": RETRIEVER,
        "seed": seed,
        "k": k,
        "n": len(per_q),
        "recall_at_k": round(sum(p["recall"] for p in per_q) / len(per_q), 4),
        "per_question": per_q,
        "passed": True,
    }
    if judgments is not None:
        qa = qa_scores(judgments, [p["qid"] for p in per_q])
        report["qa"] = qa
        report["passed"] = qa["passed"]
    return report


def report_id(report: Dict[str, Any]) -> str:
    return f"{report['dataset']}-k{report['k']}"


def write_report(report: Dict[str, Any], out_dir: Path) -> Path:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{report_id(report)}.json"
    path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return path
