"""Prepare J2 peer-review materials from the draft test queries.

- Excludes the three reviewed-ambiguous questions (q001, q026, q038) to
  produce data/processed/test_queries_candidate57.jsonl.
- Selects 21 questions stratified across pages/topics.
- Writes two files:
    docs/j2_peer_review_questions.md  -- reviewer sees only query_id + query
    docs/j2_peer_review_key.md        -- gold_chunk_id + page + snippet
- Runs the existing A3 audit on the 57-candidate file and prints the verdict.
- Read-only on the draft; never touches test_queries.jsonl.
"""
from __future__ import annotations
import argparse, json, random, subprocess, sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DRAFT = ROOT / "data" / "processed" / "test_queries_draft.jsonl"
CAND  = ROOT / "data" / "processed" / "test_queries_candidate57.jsonl"
CHUNKS = ROOT / "data" / "chunks.jsonl"
Q_DOC = ROOT / "docs" / "j2_peer_review_questions.md"
K_DOC = ROOT / "docs" / "j2_peer_review_key.md"

EXCLUDE = {"q001", "q026", "q038"}  # previously reviewed ambiguous questions
REVIEW_N = 21
SEED = 42


def read_jsonl(p: Path) -> list[dict]:
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]


def classify(page: str) -> str:
    if page.startswith("python/"):
        return "Python language"
    if "tutorial/security" in page or "advanced/security" in page or "http-basic-auth" in page:
        return "Security"
    if "dependencies" in page:
        return "Dependencies"
    if "response" in page or "additional-status-codes" in page:
        return "Responses"
    if "background-tasks" in page or "events" in page:
        return "Background / lifespan"
    if "tutorial/" in page:
        return "FastAPI tutorial"
    if "advanced/" in page or "how-to/" in page:
        return "FastAPI advanced/how-to"
    return "Other"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--review-n", type=int, default=REVIEW_N)
    args = ap.parse_args()

    if not DRAFT.is_file():
        sys.exit(f"Draft not found: {DRAFT}")

    draft = read_jsonl(DRAFT)
    chunks = {c["chunk_id"]: c for c in read_jsonl(CHUNKS)}

    kept = [q for q in draft if q["query_id"] not in EXCLUDE]
    dropped = [q for q in draft if q["query_id"] in EXCLUDE]
    if len(dropped) != len(EXCLUDE):
        print(f"WARNING: expected to exclude {len(EXCLUDE)}, actually dropped {len(dropped)}")
        print("         review the draft IDs.")
    print(f"Draft: {len(draft)} -> candidate: {len(kept)} (excluded: {sorted(EXCLUDE)})")

    CAND.parent.mkdir(parents=True, exist_ok=True)
    CAND.write_text(
        "".join(json.dumps(q, ensure_ascii=False) + "\n" for q in kept),
        encoding="utf-8",
    )
    print(f"Wrote {CAND.relative_to(ROOT)}")

    # Stratify the peer-review sample by topic.
    by_topic: dict[str, list[dict]] = defaultdict(list)
    for q in kept:
        page = chunks[q["gold_chunk_id"]]["page"]
        by_topic[classify(page)].append(q)
    rng = random.Random(SEED)
    for v in by_topic.values():
        rng.shuffle(v)
    topics = sorted(by_topic)
    rng.shuffle(topics)

    picked: list[dict] = []
    round_ = 0
    while len(picked) < args.review_n and any(by_topic.values()):
        t = topics[round_ % len(topics)]
        if by_topic[t]:
            picked.append(by_topic[t].pop())
        round_ += 1

    # Reviewer file: no gold_chunk_id, no page, no snippet.
    lines_q = [
        "# J2 peer-review — questions only",
        "",
        f"- **Date:** {__import__('datetime').date.today().isoformat()}",
        f"- **Total questions:** {len(picked)}",
        "- **Instructions:** see `docs/j2_peer_review_brief.md`.",
        "",
        "For each question, write next to it: **OK** / **AMBIGUOUS** / **WRONG-GOLD** / **SUGGESTED REFORMULATION**.",
        "",
    ]
    for i, q in enumerate(picked, 1):
        lines_q.append(f"{i}. **{q['query_id']}** — {q['query']}")
        lines_q.append("")
        lines_q.append("   → Verdict: ______   Comment: __________________________")
        lines_q.append("")
    Q_DOC.write_text("\n".join(lines_q), encoding="utf-8")
    print(f"Wrote {Q_DOC.relative_to(ROOT)} ({len(picked)} questions)")

    # Answer key: separate file, clearly labeled. Not for the reviewer.
    lines_k = [
        "# J2 peer-review — ANSWER KEY (NOT FOR THE REVIEWER)",
        "",
        "Only Ayoub and the teammate coordinating J2 should open this while",
        "reviewing `docs/j2_peer_review_questions.md`.",
        "",
    ]
    for i, q in enumerate(picked, 1):
        chunk = chunks.get(q["gold_chunk_id"])
        page = chunk["page"] if chunk else "<MISSING>"
        snippet = (chunk["text"].strip().splitlines()[0][:160] if chunk else "")
        lines_k.append(f"### {i}. {q['query_id']}")
        lines_k.append(f"- **Question:** {q['query']}")
        lines_k.append(f"- **Gold chunk:** `{q['gold_chunk_id']}`")
        lines_k.append(f"- **Page:** `{page}`")
        lines_k.append(f"- **Section:** `{(chunk or {}).get('section', '')}`")
        lines_k.append(f"- **Snippet:** {snippet}…")
        lines_k.append("")
    K_DOC.write_text("\n".join(lines_k), encoding="utf-8")
    print(f"Wrote {K_DOC.relative_to(ROOT)}")

    # Sanity: run the existing A3 audit against the 57-question candidate.
    print("\n--- Running A3 audit against the 57-question candidate ---")
    return subprocess.call(
        [sys.executable, str(ROOT / "scripts" / "audit_test_dataset.py"),
         "--queries", str(CAND),
         "--no-write-reports"],
    )


if __name__ == "__main__":
    raise SystemExit(main())