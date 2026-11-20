
from pathlib import Path
from functools import lru_cache
import hashlib
import json
import re
import statistics

# =====================================================
# CONFIGURATION
# =====================================================

ROOT = Path(__file__).resolve().parents[1]

CLEANED = ROOT / "data" / "cleaned"
OUTPUT = ROOT / "data" / "chunks.jsonl"
REPORT = ROOT / "docs" / "chunk_warnings.json"

MODEL_NAME = "intfloat/e5-small-v2"
TOKENIZER_REVISION = "ffb93f3bd4047442299a41ebb6fa998a38507c52"

MIN_WORDS = 150
TARGET_WORDS = 220
MAX_WORDS = 300
MAX_TOKENS = 480

# =====================================================
# DOCUMENTS EXCLUS DU CORPUS RAG
# =====================================================

EXCLUDED_FILES = {
    "fastapi/release-notes.txt",
    "fastapi/external-links.txt",
    "fastapi/fastapi-people.txt",
    "fastapi/how-to/testing-database.txt",
    "fastapi/newsletter.txt",
    "fastapi/help-fastapi.txt",
    # Translation/prompt regression fixture, not Python/FastAPI usage documentation.
    "fastapi/_llm-test.txt",
}

@lru_cache(maxsize=1)
def get_tokenizer():
    # Explicit class also supports recent Transformers with a tokenizer-only cache.
    # No model weights or network access are needed for corpus preparation.
    from transformers import BertTokenizer
    return BertTokenizer.from_pretrained(MODEL_NAME, revision=TOKENIZER_REVISION, local_files_only=True)

FENCE_PATTERN = re.compile(
    r"^ {0,3}(`{3,}|~{3,})(.*)$"
)

HEADING_PATTERN = re.compile(
    r"^#{1,6}\s+(.+)$"
)


# =====================================================
# 1. FONCTIONS UTILITAIRES
# =====================================================

def word_count(text):
    return len(text.split())


@lru_cache(maxsize=32768)
def token_count(text):
    return len(
        get_tokenizer().encode(
            "passage: " + text,
            add_special_tokens=True,
            truncation=False,
            verbose=False
        )
    )


def fits(text):
    return (
        word_count(text) <= MAX_WORDS
        and token_count(text) <= MAX_TOKENS
    )


def make_chunk_id(page, index):
    key = f"{page}:{index}"

    digest = hashlib.sha256(
        key.encode("utf-8")
    ).hexdigest()[:12]

    return f"chunk_{digest}"


# =====================================================
# 2. DETECTION DES BLOCS MARKDOWN
# =====================================================

def detect_opening_fence(line):

    match = FENCE_PATTERN.match(line)

    if not match:
        return None

    marker = match.group(1)
    info = match.group(2)

    if marker[0] == "`" and "`" in info:
        return None

    return marker


def is_closing_fence(line, marker):

    character = re.escape(marker[0])
    minimum = len(marker)

    return bool(
        re.match(
            rf"^ {{0,3}}{character}{{{minimum},}}[ \t]*$",
            line
        )
    )


def check_markdown_fences(text):

    active_marker = None

    for line in text.splitlines():

        if active_marker is None:

            active_marker = detect_opening_fence(line)

        elif is_closing_fence(line, active_marker):

            active_marker = None

    return active_marker is None


# =====================================================
# 3. EXTRACTION DES BLOCS
# =====================================================

def extract_blocks(text, page):

    blocks = []
    current = []

    section = "Introduction"

    in_code = False
    marker = None
    start_line = None

    def flush_text():

        nonlocal current

        content = "\n".join(current).strip()

        if content:

            blocks.append({
                "section": section,
                "text": content,
                "code": False
            })

        current = []

    for number, line in enumerate(
        text.splitlines(), start=1
    ):

        # Cas 1 : ligne dans un bloc de code
        if in_code:

            current.append(line)

            if is_closing_fence(line, marker):

                blocks.append({
                    "section": section,
                    "text": "\n".join(current),
                    "code": True
                })

                current = []
                in_code = False
                marker = None
                start_line = None

            continue

        # Cas 2 : ouverture de code
        opening = detect_opening_fence(line)

        if opening:

            flush_text()

            marker = opening
            start_line = number
            in_code = True
            current = [line]

            continue

        # Cas 3 : titre Markdown
        heading = HEADING_PATTERN.match(line)

        if heading:

            flush_text()

            section = heading.group(1).strip()
            current.append(line)
            continue

        # Cas 4 : paragraphe
        if not line.strip():

            flush_text()

        else:

            current.append(line)

    # Ne pas corriger silencieusement
    # un document structurellement incorrect.
    if in_code:

        raise ValueError(
            f"{page}: bloc Markdown non ferme "
            f"a partir de la ligne {start_line}"
        )

    flush_text()

    return blocks


# =====================================================
# 4. DECOUPAGE DU TEXTE LONG
# =====================================================

def split_long_text(text, page):

    if fits(text):
        return [text]

    # Garder au maximum les espaces
    # et les retours à la ligne.
    parts = re.findall(
        r"\S+\s*",
        text
    )

    results = []
    current = ""

    for part in parts:

        candidate = current + part

        if fits(candidate):

            current = candidate
            continue

        if current.strip():

            results.append(current.strip())
            current = ""

        if not fits(part):

            raise ValueError(
                f"{page}: element textuel "
                "trop long pour le tokenizer : "
                f"{part[:100]}"
            )

        current = part

    if current.strip():

        results.append(current.strip())

    return results


# =====================================================
# 5. DECOUPAGE DES BLOCS DE CODE
# =====================================================

def split_long_code(text, page, warnings, context=""):
    """Prefer AST statement boundaries, then complete logical Python lines."""
    import ast
    import io
    import tokenize

    def within_budget(value):
        return fits(context + "\n\n" + value if context else value)

    if within_budget(text):
        return [text]
    lines = text.splitlines()
    opening, closing = lines[0], lines[-1]
    code = lines[1:-1]
    source = "\n".join(code)
    statement_ends = set()
    logical_ends = set()
    try:
        tree = ast.parse(source)
        for node in tree.body:
            statement_ends.add(node.end_lineno)
    except SyntaxError:
        pass  # REPL, shell and deliberately incomplete documentation examples.
    try:
        for tok in tokenize.generate_tokens(io.StringIO(source).readline):
            if tok.type == tokenize.NEWLINE:
                logical_ends.add(tok.end[0])
    except (tokenize.TokenError, IndentationError, SyntaxError):
        pass

    def wrap(a, b):
        return opening + "\n" + "\n".join(code[a:b]) + "\n" + closing

    pieces, spans = [], []
    start = 0
    while start < len(code):
        end = start
        while end < len(code) and within_budget(wrap(start, end + 1)):
            end += 1
        if end == start:
            raise ValueError(f"{page}: code line {start + 1} exceeds limits; source preserved")
        if end < len(code):
            preferred = [n for n in statement_ends if start < n <= end]
            logical = [n for n in logical_ends if start < n <= end]
            end = max(preferred or logical or [end])
        pieces.append(wrap(start, end))
        spans.append([start + 1, end])
        start = end
    # Exact conservation, including indentation and blank lines.
    assert "\n".join(p.splitlines()[1:-1][i] for p in pieces
                      for i in range(len(p.splitlines()[1:-1]))) == source
    warnings.append({"page": page, "problem": "Long code block split",
                     "fragments": len(pieces), "line_ranges": spans})
    return pieces


# =====================================================
# 6. PREPARATION DES BLOCS
# =====================================================

def expand_blocks(blocks, page, warnings):

    expanded = []

    for block_index, block in enumerate(blocks):

        content = block["text"]
        context = ""

        if fits(content):

            pieces = [content]

        elif block["code"]:

            if re.search(r"(?m)^>>> ", content):
                commands = re.findall(r"(?m)^>>> (.+)$", content)
                topic = re.sub(r"\s*\{[^{}]*\}\s*", "", block["section"])
                context = f"Python console — {topic}. Command: {commands[-1]}. Output may continue across fragments."

            pieces = split_long_code(
                content,
                page,
                warnings,
                context=context
            )

        else:

            pieces = split_long_text(
                content,
                page
            )

        original_id = hashlib.sha256(
            f"{page}:{block_index}:{content}".encode("utf-8")
        ).hexdigest()[:16]
        line_start = 1
        for part, piece in enumerate(pieces, 1):
            fragment = []
            if block["code"]:
                line_end = line_start + len(piece.splitlines()[1:-1]) - 1
                fragment = [{"block_id": original_id, "part": part,
                             "parts": len(pieces), "line_start": line_start,
                             "line_end": line_end,
                             "continued": len(pieces) > 1}]
                if context:
                    fragment[0]["context"] = context
                line_start = line_end + 1
            expanded.append({
                "code_fragments": fragment,
                "section": block["section"],
                "text": context + "\n\n" + piece if context else piece,
                "code": block["code"]
            })

    return expanded


# =====================================================
# 7. CONSTRUCTION DES CHUNKS
# =====================================================

def build_chunks(blocks, page, warnings):

    chunks = []

    current = []
    sections = []
    fragments = []

    def save_current():

        nonlocal current, sections, fragments

        if not current:
            return

        content = "\n\n".join(
            current
        ).strip()

        if content:

            chunks.append({
                "section": " / ".join(
                    dict.fromkeys(sections)
                ),
                "text": content,
                "code_fragments": fragments
            })

        current = []
        sections = []
        fragments = []

    expanded = expand_blocks(
        blocks,
        page,
        warnings
    )

    for block in expanded:

        content = block["text"]

        candidate = "\n\n".join(
            current + [content]
        )

        if current and not fits(candidate):

            save_current()

            current = [content]
            sections = [block["section"]]

        else:

            current.append(content)
            sections.append(block["section"])

        fragments.extend(block["code_fragments"])
        combined = "\n\n".join(current)

        if word_count(combined) >= TARGET_WORDS:

            save_current()

    save_current()

    return chunks


# =====================================================
# 8. GENERATION DE TOUS LES CHUNKS
# =====================================================

def main():
    from quality import assign_split, write_json
    files = sorted(CLEANED.rglob("*.txt"))
    if not files:
        raise ValueError("No cleaned documents")
    chunks, warnings = [], []
    for file in files:
        page = file.relative_to(CLEANED).as_posix()
        if page in EXCLUDED_FILES:
            continue
        text = file.read_text(encoding="utf-8")
        if not text.strip():
            raise ValueError(f"Empty document: {page}")
        blocks = extract_blocks(text, page)
        page_chunks = build_chunks(blocks, page, warnings)
        if not page_chunks:
            raise ValueError(f"No content: {page}")
        for index, chunk in enumerate(page_chunks, 1):
            chunks.append({"chunk_id": make_chunk_id(page, index),
                           "page": page, **chunk, "split": None})
    for c in chunks:
        if not fits(c["text"]) or not check_markdown_fences(c["text"]):
            raise ValueError(f"Invalid chunk: {c['chunk_id']}")
    previous = None
    if OUTPUT.exists():
        previous = {c["page"]: c["split"] for c in (
            json.loads(line) for line in OUTPUT.read_text(encoding="utf-8").splitlines())}
    else:
        # The reviewed W5 partition is an artifact, not just seed 42: excluding
        # a page changes a fresh random draw. Recover it when rebuilding the JSONL.
        manifest = ROOT / "docs" / "chunking_report.json"
        if manifest.exists():
            saved = json.loads(manifest.read_text(encoding="utf-8"))["split"]
            test_pages = set(saved["test_pages"])
            previous = {page: "test" if page in test_pages else "train"
                        for family in saved["families"] for page in family}
    split_info = assign_split(chunks, previous=previous)
    temporary = OUTPUT.with_suffix(".jsonl.tmp")
    temporary.write_text("".join(json.dumps(c, ensure_ascii=False) + "\n"
                                 for c in chunks), encoding="utf-8")
    temporary.replace(OUTPUT)
    write_json(ROOT / "docs" / "chunking_report.json",
               {"warnings": warnings, "split": split_info})
    print(f"Chunks: {len(chunks)}; pages: {len({c['page'] for c in chunks})}")


if __name__ == "__main__":
    main()
