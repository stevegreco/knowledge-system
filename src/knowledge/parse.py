"""Turn a source file into clean text.

Markdown, HTML, and PDF all come out in the same shape: plain text with `#`
headings and one line per table row. The chunker never needs to know which
format a document started in.
"""

import html
import re
import warnings
from dataclasses import dataclass
from pathlib import Path

import pdfplumber
import yaml

from knowledge.config import PDF_TITLES, front_matter_value

warnings.filterwarnings("ignore", message="SOCKS support")  # noise from a trafilatura dependency
import trafilatura  # noqa: E402


@dataclass
class Parsed:
    title: str
    text: str


def parse(path: Path, cleanup: tuple[tuple[str, str], ...] = ()) -> Parsed:
    """`cleanup` is the catalog's own list of (regex, replacement) pairs. Only Markdown uses it."""
    if path.suffix == ".md":
        return parse_markdown(path, cleanup)
    return {".html": parse_html, ".pdf": parse_pdf}[path.suffix](path)


# --- Markdown -----------------------------------------------------------------

FENCE = re.compile(r"^\s*(```|~~~)")
FRONT_MATTER = re.compile(r"---\n(.*?)\n---\n", re.S)


def is_redirect(path: Path) -> bool:
    """A page that moved leaves a stub behind that only says where to. It would be found, but answers nothing."""
    front = FRONT_MATTER.match(path.read_text()) if path.suffix == ".md" else None
    return bool(front and re.search(r"^redirect_to:", front[1], re.M))


def is_concept(path: Path) -> bool:
    """In an OKF bundle, only a .md file with a non-empty `type` is knowledge. index.md and log.md are reserved
    for navigation and history, and anything else (a README, say) is not part of the bundle's knowledge."""
    if path.suffix != ".md" or path.name in ("index.md", "log.md"):
        return False
    front = FRONT_MATTER.match(path.read_text())
    return bool(front and front_matter_value(front[1], "type"))


def concept_metadata(path: Path, bundle: Path) -> dict:
    """What a reader of an OKF concept needs from its front matter: its type, whether it was replaced and by
    what, and where the knowledge came from. Trust and freshness fields stay in the file, for its maintainers."""
    front = yaml.safe_load(FRONT_MATTER.match(path.read_text())[1]) or {}
    listed = front.get("sources") or []
    sources = [
        {"title": s.get("title") or s["resource"], "resource": s["resource"]}
        for s in (listed if isinstance(listed, list) else [listed])  # OKF accepts one item without a list
        if isinstance(s, dict) and s.get("resource")
    ]
    concept = {
        "type": str(front["type"]),
        "description": str(front.get("description") or ""),
        "status": str(front.get("status") or "stable"),
        "sources": sources,
    }
    if front.get("superseded_by"):
        replacement = {"path": resolve_link(str(front["superseded_by"]), path, bundle)}
        if (bundle / replacement["path"]).exists():
            replacement["title"] = parse_markdown(bundle / replacement["path"], ()).title
        concept["superseded_by"] = replacement
    return concept


# [text](target). OKF counts only these as links: [[wikilinks]] are not.
LINK = re.compile(r"\[[^\]]*\]\(([^)\s]+)\)")


def resolve_link(target: str, path: Path, bundle: Path) -> str:
    """OKF's path rule: a leading / starts at the bundle root, anything else at the linking file's folder."""
    resolved = (bundle / target.lstrip("/")) if target.startswith("/") else (path.parent / target)
    return resolved.resolve().relative_to(bundle.resolve()).as_posix()


def concept_links(path: Path, bundle: Path) -> list[str]:
    """The bundle paths an OKF concept links to, in order and without repeats. Web links and links that leave the
    bundle are left out: they are text, not edges. Whether a target exists is checked when the links are read."""
    body = FRONT_MATTER.sub("", path.read_text(), count=1)
    links = []
    for target in LINK.findall(body):
        target = target.split("#")[0]
        if not target.endswith(".md") or re.match(r"[a-z][a-z0-9+.-]*:", target):
            continue
        try:
            resolved = resolve_link(target, path, bundle)
        except ValueError:  # ../ past the bundle root
            continue
        if resolved not in links and bundle / resolved != path:
            links.append(resolved)
    return links


def parse_markdown(path: Path, cleanup: tuple[tuple[str, str], ...]) -> Parsed:
    raw = path.read_text()
    title = path.parent.name if path.stem == "_index" else path.stem
    front = FRONT_MATTER.match(raw)
    if front:
        raw = raw[front.end():]
        found = re.search(r"^title:\s*(.+)$", front[1], re.M)
        if found:
            title = found[1].strip().strip("\"'")
    for pattern, replacement in cleanup:  # first, because the general cleanup drops markup it doesn't know
        raw = re.sub(pattern, replacement, raw)
    return Parsed(title, tidy(table_rows(clean_markup(raw))))


def clean_markup(text: str) -> str:
    """Remove website markup but keep the words inside it."""
    text = re.sub(r"<!--.*?-->|<(script|style|svg)\b.*?</\1>", "", text, flags=re.S)
    # Hugo shortcodes: {{% alert title="Note" %}} keeps "Note"; {{< youtube "id" >}} disappears.
    text = re.sub(r"\{\{[%<].*?[%>]\}\}", shortcode_label, text, flags=re.S)
    text = re.sub(r"<h([1-6])[^>]*>(.*?)</h\1>", lambda m: f"\n{'#' * int(m[1])} {m[2]}\n", text, flags=re.S)
    text = re.sub(r"<br\s*/?>", " ", text)
    text = re.sub(r"</?[a-zA-Z][a-zA-Z0-9]*(\s[^<>]*)?/?>", "", text)
    text = re.sub(r"!\[([^\]]*)\]\([^)]*\)", r"\1", text)  # images: keep the alt text
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)  # links: keep the label, drop the URL
    text = re.sub(r"[ \t]*\{[#.:][^}\n]*\}[ \t]*$", "", text, flags=re.M)  # {#anchor} and {.class}
    return html.unescape(text)


def shortcode_label(match: re.Match) -> str:
    label = re.search(r'(?:title|header|summary)="([^"]*)"', match[0])
    return f"\n{label[1]}\n" if label else ""


def table_rows(text: str) -> str:
    """Rewrite each table row as `Header: value; Header: value`.

    A long table gets split across chunks, and only the first chunk would have
    the header. This way every row makes sense alone.
    """
    out, header, in_code = [], None, False
    lines = text.split("\n")
    for i, line in enumerate(lines):
        if FENCE.match(line):
            in_code = not in_code
        if in_code or not line.lstrip().startswith("|"):
            header = None
            out.append(line)
        elif is_table_rule(line):
            continue
        elif header is None and i + 1 < len(lines) and is_table_rule(lines[i + 1]):
            header = cells(line)
        elif header is None:
            out.append(line)
        else:
            pairs = zip(header, cells(line))
            out.append("; ".join(f"{h}: {v}" if h else v for h, v in pairs if v))
    return "\n".join(out)


def is_table_rule(line: str) -> bool:
    return bool(re.fullmatch(r"\s*\|[\s:|-]*-[\s:|-]*", line))


def cells(line: str) -> list[str]:
    return [c.strip() for c in re.split(r"(?<!\\)\|", line.strip().strip("|"))]


# --- HTML ---------------------------------------------------------------------


def parse_html(path: Path) -> Parsed:
    """trafilatura finds the article inside 2 MB of navigation and returns Markdown."""
    text = trafilatura.extract(
        path.read_text(),
        output_format="markdown",
        include_tables=True,
        include_comments=False,
        favor_recall=True,
        prune_xpath="//div[contains(@class, 'text-muted')][contains(., 'Last modified')]",
    )
    if not text:
        raise ValueError("no text found in page")
    title = path.parent.name if path.stem == "index" else path.stem
    heading = re.match(r"# (.+)\n", text)
    if heading:
        title, text = heading[1], text[heading.end():]
    return Parsed(title, tidy(table_rows(text)))


# --- PDF ----------------------------------------------------------------------

PAGE_HEADER = 40  # points from the top: the 10-K repeats "Table of Contents" there
PARAGRAPH_GAP = 5  # points of empty space between lines that starts a new paragraph
MAX_HEADING = 300  # characters: longer bold text is a bold paragraph
CLAUSE = re.compile(r"(\d{1,2}\. [A-Z][\w ()/,’'-]{3,80})\. (.+)")  # "4. Processing Instructions. Where ..."


def parse_pdf(path: Path) -> Parsed:
    """A PDF has no headings or paragraphs, only positioned characters.

    Both are guessed from layout: a fully bold line is a heading, and a vertical
    gap starts a new paragraph. Tables stay as plain lines, one per row.
    """
    out: list[str] = []
    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            bold: list[str] = []  # heading lines collected so far; long headings wrap
            level, bottom = 3, 0.0
            for line in page.extract_text_lines(return_chars=True):
                if line["top"] < PAGE_HEADER:
                    continue
                gap = line["top"] - bottom > PARAGRAPH_GAP
                bottom = line["bottom"]
                heading = is_heading(line, page.width)
                if bold and (gap or not heading):
                    out.append(format_heading(bold, level))
                    bold = []
                if heading:
                    level = 4 if "Italic" in line["chars"][0]["fontname"] else 3
                    bold.append(line["text"])
                    continue
                if clause := CLAUSE.fullmatch(line["text"]):
                    out += [f"\n### {clause[1]}\n", clause[2]]
                    continue
                text = re.sub(r"^#", r"\\#", line["text"])  # a literal #, not a heading
                out.append(("\n" if gap else "") + text)
            if bold:
                out.append(format_heading(bold, level))
    return Parsed(PDF_TITLES.get(path.name, path.stem), tidy("\n".join(out)))


def is_heading(line: dict, page_width: float) -> bool:
    fonts = [c["fontname"] for c in line["chars"] if c["text"].strip()]
    return (
        all("Bold" in f for f in fonts)
        and line["x0"] < page_width / 2  # bold text on the right is a table's column header
        and re.search(r"[A-Za-z]{2}", line["text"]) is not None
        and not line["text"].startswith(("•", "●"))
    )


def format_heading(lines: list[str], level: int) -> str:
    text = " ".join(lines)
    if len(text) > MAX_HEADING:
        return f"\n{text}\n"
    if re.match(r"(PART [IV]+|EXHIBIT|Exhibit|SIGNATURES)\b", text):
        level = 1
    elif re.match(r"ITEM \d", text, re.I):
        level = 2
    return f"\n{'#' * level} {text}\n"


# --- Shared -------------------------------------------------------------------


def tidy(text: str) -> str:
    text = text.replace("\xa0", " ").replace("\x00", "")
    text = re.sub(r"[ \t]+$", "", text, flags=re.M)
    return re.sub(r"\n{3,}", "\n\n", text).strip()
