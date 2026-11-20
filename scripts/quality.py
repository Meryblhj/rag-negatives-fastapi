"""Local validation and conservative duplicate grouping; no content is discarded."""
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path, PurePosixPath, PureWindowsPath
import hashlib
import json
import random
import re

from create_chunks import (ROOT, CLEANED, OUTPUT, EXCLUDED_FILES, get_tokenizer,
                           token_count, check_markdown_fences, extract_blocks, TOKENIZER_REVISION)

SEED = 42
PASSAGE_WORDS = 50
NEAR_THRESHOLD = 0.80


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temp.replace(path)


def duplicate_analysis(chunks):
    """Exact/whitespace-normalized chunks, 5-word Jaccard, shared 50-word passages.

    All windows are inspected, so repeated passages across chunk boundaries are
    covered by the separate cleaned-page scan below. Thresholds are explicit;
    this is lexical leakage detection, not proof of semantic independence.
    """
    exact, normalized = defaultdict(list), defaultdict(list)
    shingles = []
    postings = defaultdict(list)
    for i, c in enumerate(chunks):
        exact[c["text"]].append(i)
        words = c["text"].lower().split()
        normalized[" ".join(words)].append(i)
        grams = {tuple(words[j:j + 5]) for j in range(len(words) - 4)}
        shingles.append(grams)
        if len(words) >= 30:
            for gram in grams:
                postings[gram].append(i)
    shared = Counter()
    for indices in postings.values():
        shared.update(combinations(indices, 2))
    near = []
    edges = set()
    for (i, j), overlap in sorted(shared.items()):
        score = overlap / len(shingles[i] | shingles[j])
        if score >= NEAR_THRESHOLD and chunks[i]["text"] != chunks[j]["text"]:
            near.append({"chunks": [chunks[i]["chunk_id"], chunks[j]["chunk_id"]],
                         "pages": [chunks[i]["page"], chunks[j]["page"]],
                         "jaccard": round(score, 6)})
            edges.add(tuple(sorted((chunks[i]["page"], chunks[j]["page"]))))
    for group in normalized.values():
        pages = sorted({chunks[i]["page"] for i in group})
        edges.update(combinations(pages, 2))
    # Scan full pages too: repetition may span a chunk boundary.
    passage_pages = defaultdict(set)
    for page in sorted({c["page"] for c in chunks}):
        words = (CLEANED / page).read_text(encoding="utf-8").lower().split()
        for j in range(len(words) - PASSAGE_WORDS + 1):
            digest = hashlib.sha256(" ".join(words[j:j + PASSAGE_WORDS]).encode()).digest()
            passage_pages[digest].add(page)
    passage_edges = Counter()
    for pages in passage_pages.values():
        passage_edges.update(combinations(sorted(pages), 2))
    edges.update(passage_edges)

    def groups(mapping):
        return [[chunks[i]["chunk_id"] for i in indices]
                for indices in mapping.values() if len(indices) > 1]

    return {"exact_groups": groups(exact), "normalized_groups": groups(normalized),
            "near_pairs": near,
            "shared_passages": [{"pages": list(pair), "windows": n}
                                for pair, n in sorted(passage_edges.items())]}, edges


def assign_split(chunks, previous=None):
    """Keep entire connected page families together; seed 42, target 20% pages."""
    _, edges = duplicate_analysis(chunks)
    pages = sorted({c["page"] for c in chunks})
    parent = {p: p for p in pages}

    def find(p):
        while parent[p] != p:
            parent[p] = parent[parent[p]]
            p = parent[p]
        return p

    for a, b in sorted(edges):
        parent[find(b)] = find(a)
    components = defaultdict(list)
    for p in pages:
        components[find(p)].append(p)
    families = sorted(components.values())
    random.Random(SEED).shuffle(families)
    if previous is not None:
        if any(previous.get(p) not in {"train", "test"} for p in pages):
            raise ValueError("New pages require an explicitly reviewed split")
        if any(previous[a] != previous[b] for a, b in edges):
            raise ValueError("Existing split conflicts with duplicate families")
        for c in chunks:
            c["split"] = previous[c["page"]]
        test = {p for p in pages if previous[p] == "test"}
        return {"seed": SEED, "target_test_ratio": .2, "test_pages": sorted(test),
                "families": sorted(families), "largest_family": max(map(len, families)),
                "strategy": "Preserve reviewed page assignments"}
    target = max(1, round(len(pages) * .2))
    # Subset sum gives the closest attainable number of pages without splitting a family.
    choices = {0: []}
    for index, family in enumerate(families):
        for size, selected in list(choices.items()):
            choices.setdefault(size + len(family), selected + [index])
    possible = [n for n in choices if 0 < n < len(pages)]
    if not possible:
        raise ValueError("All pages form one duplicate family; an independent test split is impossible")
    size = min(possible, key=lambda n: (abs(n - target), n))
    test = {p for i in choices[size] for p in families[i]}
    for c in chunks:
        c["split"] = "test" if c["page"] in test else "train"
    return {"seed": SEED, "target_test_ratio": .2, "test_pages": sorted(test),
            "families": sorted(families), "largest_family": max(map(len, families))}


def cross_split_audit(chunks):
    """Also catch substantial passages embedded in otherwise different chunks."""
    import ast
    postings, code, short_code = defaultdict(list), defaultdict(list), defaultdict(list)
    grams = []
    for i, c in enumerate(chunks):
        words = c["text"].lower().split()
        values = {tuple(words[j:j + 5]) for j in range(len(words) - 4)}
        grams.append(values)
        if len(words) >= 30:
            for value in values:
                postings[value].append(i)
        for block in extract_blocks(c["text"], c["page"]):
            if not block["code"]:
                continue
            source = "\n".join(block["text"].splitlines()[1:-1])
            if len(source.split()) < 20:
                if source.strip():
                    short_code[" ".join(source.split())].append((i, source))
                continue
            code[("text", " ".join(source.split()))].append(i)
            try:
                code[("ast", ast.dump(ast.parse(source), include_attributes=False))].append(i)
            except SyntaxError:
                pass  # Console output and deliberately incomplete examples.
    shared = Counter()
    for indices in postings.values():
        train = [i for i in indices if chunks[i]["split"] == "train"]
        test = [i for i in indices if chunks[i]["split"] == "test"]
        shared.update((i, j) for i in train for j in test)
    contained = []
    for (i, j), overlap in sorted(shared.items()):
        score = overlap / min(len(grams[i]), len(grams[j]))
        if overlap >= 25 and score >= .8:
            contained.append({"chunks": [chunks[i]["chunk_id"], chunks[j]["chunk_id"]],
                              "overlap_5grams": overlap, "containment": score})
    code_leaks = []
    for (method, _), indices in code.items():
        if len({chunks[i]["split"] for i in indices}) > 1:
            code_leaks.append({"method": method, "chunks": sorted({chunks[i]["chunk_id"] for i in indices})})
    short_shared = []
    for text, items in sorted(short_code.items()):
        indices = {i for i, _ in items}
        if len({chunks[i]["split"] for i in indices}) < 2:
            continue
        try:
            tree = ast.parse(items[0][1])
            functional = any(isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
                             for node in ast.walk(tree))
        except SyntaxError:
            functional = False
        short_shared.append({"text": text, "words": len(text.split()),
                             "chunks": sorted({chunks[i]["chunk_id"] for i in indices}),
                             "pages": sorted({chunks[i]["page"] for i in indices}),
                             "contains_function_or_class": functional,
                             "decision": "Review future evaluation questions: this exact short content is shared, not held-out text."})
    return {"contained_passages": contained, "identical_code": code_leaks,
            "short_shared_code": short_shared,
            "policy": {"min_chunk_words": 30, "min_shared_5grams": 25,
                       "containment_threshold": .8, "min_code_words": 20,
                       "code_normalization": "whitespace and Python AST; names/literals preserved"}}


def review_fragments(chunks, originals, observed):
    """Record semantic context separately from standalone executability."""
    import ast
    lookup = {(m["block_id"], m["part"]): c
              for c in chunks for m in c.get("code_fragments", [])}
    records, problems = [], []
    unique = set()
    for key, parts in sorted(observed.items()):
        if len(parts) <= 1:
            continue
        source = "\n".join(originals[key])
        unique.add(source)
        console = bool(re.search(r"(?m)^>>> ", source))
        statuses = []
        for meta, lines in parts:
            try:
                ast.parse("\n".join(lines))
                parseable = True
            except SyntaxError:
                parseable = False
            # A traceback/list output is valid documentation, not runnable Python.
            chunk = lookup[key, meta["part"]]
            acceptable = (bool(meta.get("context")) and meta["context"] in chunk["text"]) if console else parseable
            if not acceptable:
                problems.append({"block_id": key, "part": meta["part"]})
            statuses.append({"part": meta["part"], "standalone_syntax": parseable,
                             "console_context": meta.get("context"), "accepted_for_retrieval": acceptable})
        records.append({"block_id": key, "page": lookup[key, 1]["page"],
                        "kind": "console_output" if console else "python_statements",
                        "parts": statuses,
                        "decision": "Retain with page/section and original-block lineage; runtime dependencies may be in neighbouring fragments."})
    return {"split_blocks": len(records), "unique_originals": len(unique),
            "fragments": sum(len(r["parts"]) for r in records),
            "problematic_fragments": problems, "review": records,
            "semantic_evaluation": "Structural/content review only; no annotated retrieval metric has been measured."}


def load_corpus(path=OUTPUT):
    """Load the delivery JSONL without raw documents, tokenizer or training libraries."""
    chunks = []
    ids = set()
    for number, line in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            raise ValueError(f"Blank JSONL line {number}")
        c = json.loads(line)
        if not isinstance(c, dict) or not {"chunk_id", "page", "section", "text", "split"} <= c.keys():
            raise ValueError(f"Missing fields on line {number}")
        if any(not isinstance(c[k], str) or not c[k].strip()
               for k in ("chunk_id", "page", "section", "text")):
            raise ValueError(f"Invalid field type/value on line {number}")
        page = PurePosixPath(c["page"])
        if ("\\" in c["page"] or page.is_absolute() or PureWindowsPath(c["page"]).drive
                or ".." in page.parts or "." in c["page"].split("/")
                or page.as_posix() != c["page"] or page.suffix != ".txt"
                or not page.parts or page.parts[0] not in {"fastapi", "python"}):
            raise ValueError(f"Unsafe/noncanonical page on line {number}: {c['page']}")
        if not isinstance(c["split"], str) or c["split"] not in {"train", "test"}:
            raise ValueError(f"Invalid split on line {number}")
        if c["chunk_id"] in ids:
            raise ValueError(f"Duplicate chunk ID on line {number}")
        ids.add(c["chunk_id"])
        fragments = c.get("code_fragments", [])
        if not isinstance(fragments, list):
            raise ValueError(f"Invalid code_fragments on line {number}")
        for m in fragments:
            required = {"block_id", "part", "parts", "line_start", "line_end", "continued"}
            if (not isinstance(m, dict) or not required <= m.keys()
                    or not isinstance(m["block_id"], str) or not m["block_id"]
                    or any(type(m[k]) is not int for k in ("part", "parts", "line_start", "line_end"))
                    or not 1 <= m["part"] <= m["parts"] or m["line_start"] < 1
                    or m["line_end"] < m["line_start"] - 1
                    or type(m["continued"]) is not bool or m["continued"] != (m["parts"] > 1)
                    or ("context" in m and (not isinstance(m["context"], str) or not m["context"]))):
                raise ValueError(f"Invalid code continuity metadata on line {number}")
        chunks.append(c)
    if not chunks:
        raise ValueError("Empty JSONL")
    splits = defaultdict(set)
    for c in chunks:
        splits[c["page"]].add(c["split"])
    if any(len(value) != 1 for value in splits.values()):
        raise ValueError("A document belongs to both splits")
    return chunks


def corpus_only():
    """Delivery check: no raw sources or re-extraction, and no output mutation."""
    chunks = load_corpus()
    for c in chunks:
        if (not check_markdown_fences(c["text"]) or len(c["text"].split()) > 300
                or token_count(c["text"]) > 480):
            raise ValueError(f"Invalid delivery chunk: {c['chunk_id']}")
    print(json.dumps({"chunks": len(chunks), "splits": dict(Counter(c["split"] for c in chunks)),
                      "corpus_sha256": hashlib.sha256(OUTPUT.read_bytes()).hexdigest(),
                      "raw_sources_required": False}, indent=2))


def main():
    chunks = load_corpus()
    errors = []
    ids = [c["chunk_id"] for c in chunks]
    if len(ids) != len(set(ids)):
        errors.append("Duplicate IDs")
    page_splits = defaultdict(set)
    for c in chunks:
        page_splits[c["page"]].add(c["split"])
        if (not check_markdown_fences(c["text"]) or len(c["text"].split()) > 300
                or token_count(c["text"]) > 480 or c["split"] not in {"train", "test"}):
            errors.append(c["chunk_id"])
    if any(len(s) != 1 for s in page_splits.values()):
        errors.append("Page leakage")
    documents = sorted(CLEANED.rglob("*.txt"))
    expected_pages = {p.relative_to(CLEANED).as_posix() for p in documents} - EXCLUDED_FILES
    if set(page_splits) != expected_pages:
        errors.append("Missing/unexpected pages")
    for p in documents:
        text = p.read_text(encoding="utf-8")
        if not text.strip() or not check_markdown_fences(text) or "\ufffd" in text:
            errors.append(f"Invalid cleaned document: {p}")
        if re.search(r"(?m)^\s*(`{3,}|~{3,})API reference:", text):
            errors.append(f"Joined fence/API reference: {p}")
        from clean_docs import markdown_parts
        prose = "\n".join(part for code, part in markdown_parts(text) if not code)
        if re.search(r"\{\*\s+[^{}]+?\*\}|(?m:^\s*(?:///|:::))", prose):
            errors.append(f"Unresolved directive: {p}")
    # Validate all code lineage and reconstruct original blocks exactly.
    originals = {}
    for page in sorted(expected_pages):
        source_blocks = extract_blocks((CLEANED / page).read_text(encoding="utf-8"), page)
        def compact(blocks):
            return re.sub(r"\s+", "", "".join(
                "\n".join(b["text"].splitlines()[1:-1]) if b["code"] else b["text"]
                for b in blocks))
        generated_blocks = []
        for c in chunks:
            if c["page"] != page:
                continue
            contexts = {m["context"] for m in c.get("code_fragments", []) if m.get("context")}
            for b in extract_blocks(c["text"], page):
                if not b["code"] and b["text"] in contexts:
                    continue  # Explicit generated context; all original content remains checked.
                generated_blocks.append(b)
        if compact(source_blocks) != compact(generated_blocks):
            errors.append(f"Page content lost/reordered: {page}")
        for index, block in enumerate(source_blocks):
            if block["code"]:
                digest = hashlib.sha256(f"{page}:{index}:{block['text']}".encode()).hexdigest()[:16]
                originals[digest] = block["text"].splitlines()[1:-1]
    observed = defaultdict(list)
    for c in chunks:
        blocks = [b for b in extract_blocks(c["text"], c["page"]) if b["code"]]
        metadata = c.get("code_fragments", [])
        if len(blocks) != len(metadata):
            errors.append(f"Code metadata: {c['chunk_id']}")
        for block, meta in zip(blocks, metadata):
            observed[meta["block_id"]].append((meta, block["text"].splitlines()[1:-1]))
    if set(observed) != set(originals):
        errors.append("Missing original code blocks")
    for key, parts in observed.items():
        parts.sort(key=lambda item: item[0]["part"])
        if [line for _, lines in parts for line in lines] != originals.get(key):
            errors.append(f"Code content lost: {key}")
        position = 1
        for part, (meta, lines) in enumerate(parts, 1):
            if (meta["part"] != part or meta["parts"] != len(parts)
                    or meta["line_start"] != position or meta["line_end"] != position + len(lines) - 1):
                errors.append(f"Code continuity: {key}")
            position += len(lines)
    duplicates, edges = duplicate_analysis(chunks)
    leakage = [list(pair) for pair in sorted(edges)
               if page_splits[pair[0]] != page_splits[pair[1]]]
    if leakage:
        errors.append("Repeated content crosses splits")
    extra_leakage = cross_split_audit(chunks)
    if extra_leakage["contained_passages"] or extra_leakage["identical_code"]:
        errors.append("Embedded/normalized code content crosses splits")
    fragment_review = review_fragments(chunks, originals, observed)
    if fragment_review["problematic_fragments"]:
        errors.append("Uncontextualized or damaged code fragments")
    from clean_docs import BASE64
    binary_chunks = [c["chunk_id"] for c in chunks if BASE64.search(c["text"])]
    if binary_chunks:
        errors.append("Unnormalized binary payload in chunks")
    words = [len(c["text"].split()) for c in chunks]
    tokens = [token_count(c["text"]) for c in chunks]
    # Check the exact tokenizer asset used, without relying on its cache location.
    tokenizer_hash = hashlib.sha256(get_tokenizer().backend_tokenizer.to_str().encode()).hexdigest()
    from extract_docs import audit_sources
    unavailable = [p.relative_to(CLEANED).as_posix() for p in documents
                   if "Source excerpt unavailable locally:" in p.read_text(encoding="utf-8")]
    from importlib.metadata import version
    import platform
    report = {"sources": audit_sources(),
              "corpus_sha256": hashlib.sha256(OUTPUT.read_bytes()).hexdigest(),
              "runtime": {"python": platform.python_version(),
                          "packages": {p: version(p) for p in ("transformers", "beautifulsoup4")}},
              "documents": len(documents), "excluded": sorted(EXCLUDED_FILES),
              "pages": len(page_splits), "chunks": len(chunks),
              "chunks_by_split": dict(Counter(c["split"] for c in chunks)),
              "pages_by_split": dict(Counter(next(iter(v)) for v in page_splits.values())),
              "max_words": max(words), "max_tokens_with_passage_prefix": max(tokens),
              "short_under_30": sum(w < 30 for w in words),
              "original_code_blocks": len(originals),
              "continued_blocks": sum(len(parts) > 1 for parts in observed.values()),
              "tokenizer": "intfloat/e5-small-v2", "tokenizer_sha256": tokenizer_hash,
              "tokenizer_revision": TOKENIZER_REVISION,
              "duplicates": duplicates, "cross_split_duplicate_pages": leakage,
              "cross_split_extended_audit": extra_leakage,
              "fragment_review": fragment_review,
              "binary_payload_chunks": binary_chunks,
              "duplicate_policy": {"near_jaccard_5grams": NEAR_THRESHOLD,
                                   "near_min_words": 30, "exact_passage_words": PASSAGE_WORDS},
              "errors": errors,
              "w5_status": "complete" if not errors else "in_progress",
              "handoff_warnings": ["Short exact code blocks are shared across splits; review evaluation questions and all relevant IDs."]
                  if extra_leakage["short_shared_code"] else [],
              "source_excerpts_unavailable": unavailable,
              "scope_review": {"page": "fastapi/_llm-test.txt", "decision": "Exclude from retrieval; raw and cleaned originals retained.",
                               "reason": "Translation/prompt regression fixture with invented examples, not API usage documentation."},
              "missing_reference_impact": {
                  "page": "fastapi/how-to/configure-swagger-ui.txt",
                  "symbol": "fastapi.openapi.docs.swagger_ui_default_parameters",
                  "verified_official_source": "https://raw.githubusercontent.com/fastapi/fastapi/master/fastapi/openapi/docs.py",
                  "finding": "Upstream symbol exists; old line range 9:24 is no longer reliable on the moving branch.",
                  "impact": "Missing enumeration of default Swagger UI values only. Three local configuration examples remain. Do not use this corpus alone as gold for exhaustive default-value questions.",
                  "resolution": "Keep explicit missing-excerpt marker; do not inject a different upstream version into the historical corpus."},
              "limitations": ["Lexical checks do not prove semantic independence.",
                              "Code fragments can require surrounding context.",
                              "Human review and at least 50 annotated evaluation queries remain required."]}
    write_json(ROOT / "docs" / "quality_report.json", report)
    print(json.dumps({k: v for k, v in report.items() if k not in {"sources", "duplicates", "excluded", "fragment_review"}}, indent=2))
    if errors:
        raise ValueError(f"Quality failed: {errors[:10]}")


def finalize_w5():
    """Apply reviewed corrections to three pages, keeping every other chunk/split."""
    import clean_docs
    import create_chunks as chunking
    before = [json.loads(line) for line in OUTPUT.read_text(encoding="utf-8").splitlines()]
    previous = {c["page"]: c["split"] for c in before}
    targets = {"fastapi/advanced/stream-data.txt", "python/modules.txt", "python/exceptions.txt"}
    excluded = "fastapi/_llm-test.txt"
    stream = "fastapi/advanced/stream-data.txt"
    stats, references = Counter(), []
    cleaned_stream = clean_docs.clean_markdown(
        (clean_docs.RAW / "fastapi/advanced/stream-data.md").read_text(encoding="utf-8"), stats, references)
    generated, warnings = {}, []
    for page in sorted(targets):
        text = cleaned_stream if page == stream else (CLEANED / page).read_text(encoding="utf-8")
        blocks = chunking.extract_blocks(text, page)
        rows = chunking.build_chunks(blocks, page, warnings)
        generated[page] = [{"chunk_id": chunking.make_chunk_id(page, index), "page": page,
                            **row, "split": previous[page]} for index, row in enumerate(rows, 1)]
        if any(not chunking.fits(c["text"]) or not check_markdown_fences(c["text"]) for c in generated[page]):
            raise ValueError(f"W5 correction exceeds budgets: {page}")
    chunks, emitted = [], set()
    for c in before:
        page = c["page"]
        if page == excluded:
            continue
        if page in targets:
            if page not in emitted:
                chunks.extend(generated[page])
                emitted.add(page)
        else:
            chunks.append(c)
    # Full-page duplicate scan uses the corrected stream text, not historical binary data.
    stream_path = CLEANED / stream
    if stream_path.read_text(encoding="utf-8") != cleaned_stream:
        temporary = stream_path.with_suffix(".txt.tmp")
        temporary.write_text(cleaned_stream, encoding="utf-8")
        temporary.replace(stream_path)
    split_info = assign_split(chunks, previous=previous)
    extra_audit = cross_split_audit(chunks)
    if extra_audit["contained_passages"] or extra_audit["identical_code"]:
        raise ValueError("W5 correction conflicts with reviewed split")
    temporary = OUTPUT.with_suffix(".jsonl.tmp")
    temporary.write_text("".join(json.dumps(c, ensure_ascii=False) + "\n" for c in chunks), encoding="utf-8")
    temporary.replace(OUTPUT)
    cleaning_path = ROOT / "docs/cleaning_report.json"
    cleaning = json.loads(cleaning_path.read_text(encoding="utf-8"))
    cleaning["pages"][stream] = {"examples": references}
    cleaning["stats"]["base64_replacements"] = (
        cleaning["stats"].get("base64_replacements", 0)
        - cleaning.get("w5_included_base64_replacements", 0) + stats["base64_replacements"])
    cleaning["w5_included_base64_replacements"] = stats["base64_replacements"]
    write_json(cleaning_path, cleaning)
    chunking_path = ROOT / "docs/chunking_report.json"
    chunk_report = json.loads(chunking_path.read_text(encoding="utf-8"))
    chunk_report["warnings"] = [w for w in chunk_report["warnings"] if w["page"] not in targets] + warnings
    chunk_report["split"] = split_info
    chunk_report["w5_corrections"] = {"pages_rechunked": sorted(targets), "excluded_page": excluded,
                                      "other_chunks_and_page_splits_preserved": True}
    write_json(chunking_path, chunk_report)
    print(f"W5 targeted correction: {len(before)} -> {len(chunks)} chunks; existing splits preserved")


def self_test():
    """Regression checks for corruption and leakage cases; no permanent fixtures."""
    import ast
    import tempfile
    import clean_docs
    import create_chunks as chunking
    passed = []
    # Load the existing metrics module by path so this works from any cwd.
    import importlib.util
    import math
    spec = importlib.util.spec_from_file_location("corpus_metrics_test", ROOT / "src/metrics.py")
    metrics = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(metrics)
    sample_scores = metrics.evaluate([["b", "x", "a"]], [{"a", "b"}], ks=(1, 3))
    assert sample_scores["Recall@1"] == .5 and sample_scores["Recall@3"] == 1
    assert sample_scores["MRR@1"] == 1
    assert math.isclose(sample_scores["nDCG@3"], 1.5 / (1 + 1 / math.log2(3)))
    assert metrics.mrr_at_k([["x", "a"]], ["a"], 1) == 0
    for ranked, gold in [([["a"]], ["a", "b"]), ([["a", "a"]], ["a"]), ([], [])]:
        try:
            metrics.evaluate(ranked, gold)
        except ValueError:
            pass
        else:
            raise AssertionError("Invalid metric inputs accepted")
    passed.append("Multi-positive retrieval metrics, rank cutoffs and invalid inputs")
    stats = Counter()
    sample = ('# Title\n\n/// note | Useful\nKeep this.\n///\n\n'
              '//// tab | Python\n```python\ndef f():\n'
              '    return "<span>legitimate</span>"\n```\n////\n\n'
              '::: fastapi.FastAPI\n    options:\n        members:\n            - get\n')
    cleaned = clean_docs.clean_markdown(sample, stats, [])
    assert '    return "<span>legitimate</span>"' in cleaned
    assert "Note: Useful" in cleaned and "Tab: Python" in cleaned
    assert "API reference: fastapi.FastAPI" in cleaned and "Members: get" in cleaned
    assert "```API" not in cleaned and "options:" not in cleaned
    assert clean_docs.clean_markdown(cleaned, Counter(), []) == cleaned
    assert clean_docs.strip_presentation('Use `<span>code</span>` and <span>text</span>') == 'Use `<span>code</span>` and text'
    literal = '```text\n{* ../../docs_src/not-a-real-include.py *}\n```\n'
    assert clean_docs.clean_markdown(literal, Counter(), []) == literal
    passed.append("Markdown cleanup preserves code and is idempotent")

    html = '<main><nav>Noise</nav><h1>Title</h1><p>Useful</p><pre>def f():\n    return 1\n```</pre></main>'
    text = clean_docs.clean_html(html)
    assert "Noise" not in text and "# Title" in text and "    return 1" in text
    assert check_markdown_fences(text)
    passed.append("BeautifulSoup preserves indentation and embedded fences")

    assert check_markdown_fences('~~~~python\nprint("```")\n~~~~')
    assert not check_markdown_fences('```python\nvalue = 1\n~~~')
    try:
        extract_blocks('```python\nvalue = 1', 'invalid.txt')
    except ValueError:
        pass
    else:
        raise AssertionError("Unclosed code accepted")
    passed.append("Mixed/variable Markdown fences and fail-closed parsing")

    original = '```python\n' + '\n\n'.join(
        f'def function_{i}():\n    return {i}' for i in range(100)) + '\n```'
    pieces = chunking.split_long_code(original, 'test.txt', [])
    assert len(pieces) > 1
    for piece in pieces:
        ast.parse('\n'.join(piece.splitlines()[1:-1]))
        assert chunking.fits(piece)
    assert '\n'.join(line for p in pieces for line in p.splitlines()[1:-1]) == '\n'.join(original.splitlines()[1:-1])
    passed.append("Large code split retains complete functions and every line")

    original = '```python\ndef huge():\n' + '\n'.join(f'    value_{i} = ({i} +\n        {i+1})' for i in range(200)) + '\n```'
    pieces = chunking.split_long_code(original, 'huge.txt', [])
    assert all(chunking.fits(p) and check_markdown_fences(p) for p in pieces)
    assert all(not p.splitlines()[-2].rstrip().endswith('+') for p in pieces)
    assert '\n'.join(line for p in pieces for line in p.splitlines()[1:-1]) == '\n'.join(original.splitlines()[1:-1])
    passed.append("Oversized function split respects logical multiline statements")

    payload = '```python\nimage_base64 = "' + 'A' * 600 + '"\n```'
    out = clean_docs.clean_markdown(payload, Counter(), [])
    assert '<base64_image_data>' in out
    assert 'A' * 600 not in out and check_markdown_fences(out)
    passed.append("Targeted Base64 shortening remains valid Python syntax")

    original_dir = clean_docs.DOCS_SRC
    with tempfile.TemporaryDirectory() as temp:
        clean_docs.DOCS_SRC = Path(temp)
        try:
            (Path(temp) / "example.py").write_text('image_base64 = "' + 'A' * 600 + '"', encoding="utf-8")
            stats = Counter()
            result = clean_docs.clean_markdown('{* ../../docs_src/example.py *}', stats, [])
            assert '<base64_image_data>' in result and stats['base64_replacements'] == 1
        finally:
            clean_docs.DOCS_SRC = original_dir
    passed.append("Included Python payloads are normalized after reference resolution")

    text = '```\n>>> dir(sys)\n[' + '\n'.join('    "symbol_' + str(i) + '",' for i in range(240)) + '\n]\n```'
    blocks = chunking.extract_blocks(text, 'console.txt')
    rows = chunking.build_chunks(blocks, 'console.txt', [])
    assert len(rows) > 1
    for row in rows:
        assert chunking.fits(row['text']) and check_markdown_fences(row['text'])
        assert 'Command: dir(sys)' in row['text']
        assert all(m.get('context') for m in row['code_fragments'])
    passed.append("Console continuations carry command context within token budgets")

    code = '```python\n' + '\n'.join(f'value_{i} = {i}' for i in range(25)) + '\n```'
    records = [{'chunk_id': 'a', 'page': 'a.txt', 'split': 'train', 'text': code},
               {'chunk_id': 'b', 'page': 'b.txt', 'split': 'test', 'text': 'Different introduction.\n\n' + code}]
    extra = cross_split_audit(records)
    assert extra['contained_passages'] and extra['identical_code']
    short = '```python\n@app.get("/items/{item_id}")\nasync def read_item(item_id: int):\n    return {"item_id": item_id}\n```'
    records = [{'chunk_id': 'a', 'page': 'a.txt', 'split': 'train', 'text': short},
               {'chunk_id': 'b', 'page': 'b.txt', 'split': 'test', 'text': 'Another topic.\n\n' + short}]
    tiny = cross_split_audit(records)['short_shared_code']
    assert len(tiny) == 1 and tiny[0]['contains_function_or_class']
    passed.append("Cross-split embedded code is detected despite different surrounding prose")

    missing = '{* ../../docs_src/not-present-12345.py *}'
    try:
        clean_docs.clean_markdown(missing, Counter(), [])
    except ValueError:
        pass
    else:
        raise AssertionError("Missing example silently accepted")
    passed.append("Missing docs_src examples fail explicitly")

    global CLEANED
    previous = CLEANED
    with tempfile.TemporaryDirectory() as temp:
        CLEANED = Path(temp)
        try:
            shared = ' '.join(f'word{i}' for i in range(70))
            texts = [shared + ' ending A', shared + ' ending B', 'entirely different topic']
            records = []
            for index, value in enumerate(texts):
                page = f'page{index}.txt'
                (CLEANED / page).write_text(value, encoding='utf-8')
                records.append({'chunk_id': str(index), 'page': page, 'text': value})
            report, edges = duplicate_analysis(records)
            assert report['near_pairs'] and report['shared_passages']
            assert ('page0.txt', 'page1.txt') in edges
            first = assign_split(records)
            splits = [c['split'] for c in records]
            assert splits[0] == splits[1] and splits[0] != splits[2]
            assert assign_split(records) == first
            previous_split = {c['page']: c['split'] for c in records}
            assert assign_split(records, previous_split)['strategy'] == 'Preserve reviewed page assignments'
            assert [c['split'] for c in records] == splits
        finally:
            CLEANED = previous
    passed.append("Repeated passages and near duplicates stay in deterministic page families")
    print(json.dumps({"regression_checks_passed": passed}, indent=2))


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--finalize-w5", action="store_true", help="Apply the reviewed W5 corrections only")
    parser.add_argument("--corpus-only", action="store_true", help="Check the delivery without raw sources or rewriting outputs")
    args = parser.parse_args()
    if args.self_test:
        self_test()
    elif args.corpus_only:
        corpus_only()
    else:
        if args.finalize_w5:
            finalize_w5()
        main()
