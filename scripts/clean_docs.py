"""Clean original local sources, resolve examples and validate before writing."""
from pathlib import Path
from collections import Counter
from bs4 import BeautifulSoup, NavigableString, Tag
import json
import re

from create_chunks import ROOT, detect_opening_fence, is_closing_fence, check_markdown_fences
from quality import write_json

RAW = ROOT / "data" / "raw"
CLEANED = ROOT / "data" / "cleaned"
DOCS_SRC = RAW / "docs_src"
EXAMPLE = re.compile(r"\{\*\s*(?:\.\./)+docs_src/(?P<path>[\w./-]+\.py)(?P<options>[^{}]*?)\s*\*\}", re.DOTALL)
BASE64 = re.compile(r"(?P<prefix>\b(?:image_base64|base64_data)\s*=\s*)(?P<q>['\"])[A-Za-z0-9+/=]{500,}(?P=q)")


def markdown_parts(text):
    """A line-aware fence parser, shared semantics with chunk validation."""
    current, marker = [], None
    for line in text.splitlines(keepends=True):
        if marker:
            current.append(line)
            if is_closing_fence(line.rstrip("\r\n"), marker):
                yield True, "".join(current)
                current, marker = [], None
        else:
            opening = detect_opening_fence(line.rstrip("\r\n"))
            if opening:
                if current:
                    yield False, "".join(current)
                current, marker = [line], opening
            else:
                current.append(line)
    if marker:
        raise ValueError("Unclosed original Markdown fence")
    if current:
        yield False, "".join(current)


def strip_presentation_fragment(text):
    # Only outside code; preserve inline code and links by only parsing HTML tags.
    text = re.sub(r"<!--.*?-->", "", text, flags=re.DOTALL)
    text = re.sub(r"<(?:style|iframe)\b[^>]*>.*?</(?:style|iframe)\s*>", "", text,
                  flags=re.DOTALL | re.IGNORECASE)
    text = re.sub(r"<img\b[^>]*>", "", text, flags=re.IGNORECASE)
    return re.sub(r"</?(?:span|font|div|b|i|strong|em)\b[^>]*>", "", text, flags=re.IGNORECASE)


def strip_presentation(text):
    # Inline code is also technical content, even when it contains HTML tags.
    parts, position = [], 0
    for match in re.finditer(r"(?<!`)(`+)(?!`)(.*?)(?<!`)\1(?!`)", text, re.DOTALL):
        parts.extend((strip_presentation_fragment(text[position:match.start()]), match[0]))
        position = match.end()
    parts.append(strip_presentation_fragment(text[position:]))
    return "".join(parts)


def clean_markdown(text, stats, references):
    text, count = re.subn(r"\A---[^\n]*\n.*?\n---[^\n]*(?:\n|$)", "", text, count=1, flags=re.DOTALL)
    stats["front_matter_removed"] += count
    out = []
    for code, part in markdown_parts(text):
        if code:
            # Decorative spans are removed only from console output, never Python/HTML examples.
            if re.match(r"^\s*(?:`{3,}|~{3,})(?:console|bash|shell)", part):
                part = re.sub(r"</?(?:span|font|u)\b[^>]*>", "", part, flags=re.IGNORECASE)
            part, count = BASE64.subn(lambda m: m["prefix"] + m["q"] + "<base64_image_data>" + m["q"], part)
            stats["base64_replacements"] += count
            out.append(part)
            continue
        part = strip_presentation(part)
        # Preserve API member names; remove only the renderer configuration syntax.
        def api(match):
            stats["api_directives"] += 1
            symbol, config = match.group(1), match.group(2)
            members = re.findall(r"(?m)^\s*-\s*([\w.]+)\s*$", config)
            return "\nAPI reference: " + symbol + ("\nMembers: " + ", ".join(members) if members else "") + "\n\n"
        part = re.sub(r"(?m)^[ \t]*:::[ \t]+([\w.]+)[ \t]*\n((?:[ \t]+[^\n]*(?:\n|$)|[ \t]*\n)*)", api, part)
        part = re.sub(r"(?m)^[ \t]*/{3,}[ \t]+([\w-]+)(?:[ \t]*\|[ \t]*(.*))?[ \t]*$",
                      lambda m: "\n" + m[1].capitalize() + (": " + m[2].strip() if m[2] else ":") + "\n", part)
        part = re.sub(r"(?m)^[ \t]*/{3,}[ \t]*$", "", part)
        # Tab labels carry pedagogical context.
        part = re.sub(r'(?m)^[ \t]*===[ \t]+"([^"]+)"[ \t]*$', r"\nVariant: \1\n", part)
        part = re.sub(r"(?m)[ \t]+$", "", part)
        part = re.sub(r"\n{3,}", "\n\n", part)
        out.append(part)
    text = "".join(out)
    def example(match):
        relative = Path(match["path"])
        if relative.is_absolute() or ".." in relative.parts:
            raise ValueError(f"Unsafe example path: {relative}")
        source = DOCS_SRC / relative
        if not source.is_file():
            raise ValueError(f"Missing example: {source}")
        content = source.read_text(encoding="utf-8").rstrip("\r\n")
        # Includes are inserted after the Markdown cleanup pass. Normalize their
        # binary payload here too; otherwise a 4 KB image can form its own chunk.
        content, count = BASE64.subn(
            lambda m: m["prefix"] + m["q"] + "<base64_image_data>" + m["q"], content)
        stats["base64_replacements"] += count
        # Keep the full original, as in the previous resolver. ln/hl are display hints,
        # recorded in the report rather than silently removing surrounding code.
        references.append({"path": relative.as_posix(), "display_options": match["options"].strip()})
        stats["resolved"] += 1
        fence = "`" * max(3, max((len(m[0]) + 1 for m in re.finditer(r"`+", content)), default=3))
        return "\n\nCode example: docs_src/" + relative.as_posix() + "\n\n" + fence + "python\n" + content + "\n" + fence + "\n\n"
    def source_reference(match):
        # One existing include targets FastAPI implementation, not docs_src.
        # Preserve its path/range explicitly; do not fabricate the absent excerpt.
        stats["external_source_references"] += 1
        return "\nSource excerpt unavailable locally: " + match[1].strip() + "\n"
    text = "".join(part if code else re.sub(r"\{\*\s+([^{}]+?)\s*\*\}", source_reference,
                                           EXAMPLE.sub(example, part))
                   for code, part in markdown_parts(text))
    if not check_markdown_fences(text):
        raise ValueError("Unbalanced cleaned Markdown")
    return text.strip() + "\n"


BLOCK_TAGS = {
    "article", "section", "div",
    "p", "h1", "h2", "h3", "h4",
    "h5", "h6", "ul", "ol", "li",
    "blockquote", "table", "tr"
}


def extract_html_content(node):
    """
    Transforme le HTML en texte structuré.

    Les paragraphes restent complets.
    Les exemples de code conservent leur indentation.
    """

    if isinstance(node, NavigableString):
        return str(node)

    if not isinstance(node, Tag):
        return ""

    if node.name == "pre":
        code = node.get_text("", strip=False).strip("\n")
        fence = "`" * max(3, max((len(m[0]) + 1 for m in re.finditer(r"`+", code)), default=3))
        return "\n\n" + fence + "\n" + code + "\n" + fence + "\n\n"

    if node.name == "br":
        return "\n"

    if node.name in {"script", "style", "nav"}:
        return ""

    content = "".join(
        extract_html_content(child)
        for child in node.children
    )

    if node.name in {"h1", "h2", "h3", "h4", "h5", "h6"}:
        level = int(node.name[1])
        title = re.sub(r"\s+", " ", content).strip()
        return "\n\n" + "#" * level + " " + title + "\n\n"

    if node.name == "li":
        return "\n- " + content.strip() + "\n"

    if node.name in BLOCK_TAGS:
        return "\n\n" + content.strip() + "\n\n"

    return content


# =====================================================
# 4. NETTOYAGE DES DOCUMENTS HTML PYTHON
# =====================================================

def clean_html(html):

    soup = BeautifulSoup(html, "html.parser")

    # Supprimer les menus, scripts et éléments inutiles
    for tag in soup.select(
        "nav, footer, header, script, style, "
        ".sphinxsidebar, .related, "
        ".headerlink, .toctree-wrapper"
    ):
        tag.decompose()

    # Sélectionner le contenu principal
    main = soup.select_one(
        'article, main, [role="main"], .body'
    )

    if main is None:
        main = soup.body or soup

    # Convertir le contenu HTML en texte
    text = extract_html_content(main)

    # Nettoyer les espaces en dehors des blocs de code
    parts = re.split(
        r"(```[\s\S]*?```)",
        text
    )

    cleaned_parts = []

    for part in parts:

        if part.startswith("```"):
            # Ne pas toucher à l'indentation du code
            cleaned_parts.append(part)
        else:
            part = re.sub(r"[ \t]+", " ", part)
            part = re.sub(r" *\n *", "\n", part)
            part = re.sub(r"\n{3,}", "\n\n", part)
            cleaned_parts.append(part)

    return "".join(cleaned_parts).strip() + "\n"


def main():
    stats = Counter()
    documents, pending = {}, []
    for source, pattern in (("fastapi", "*.md"), ("python", "*.html")):
        for file in sorted((RAW / source).rglob(pattern)):
            page = (Path(source) / file.relative_to(RAW / source)).with_suffix(".txt")
            references = []
            text = file.read_text(encoding="utf-8")
            cleaned = clean_markdown(text, stats, references) if source == "fastapi" else clean_html(text)
            if not cleaned.strip() or not check_markdown_fences(cleaned):
                raise ValueError(f"Invalid cleaned page: {page}")
            documents[page.as_posix()] = {"examples": references}
            pending.append((CLEANED / page, cleaned))
    if not pending:
        raise ValueError("No raw documents")
    # Validate every page before modifying any output.
    for destination, cleaned in pending:
        destination.parent.mkdir(parents=True, exist_ok=True)
        if not destination.exists() or destination.read_text(encoding="utf-8") != cleaned:
            temporary = destination.with_suffix(".txt.tmp")
            temporary.write_text(cleaned, encoding="utf-8")
            temporary.replace(destination)
    write_json(ROOT / "docs" / "cleaning_report.json",
               {"documents": len(pending), "stats": dict(stats), "pages": documents})
    print(f"Cleaned documents: {len(pending)}; references resolved: {stats['resolved']}")


if __name__ == "__main__":
    main()
