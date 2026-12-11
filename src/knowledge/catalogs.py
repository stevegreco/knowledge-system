"""The catalogs: each body of knowledge, where its files are, how to clean them, and who may see what.

Adding a catalog: an entry in _catalogs below, a folder of files, then `uv run ingest --catalog NAME`.
OKF bundles need no entry: each one in data/raw/okf describes itself.
"""

import re
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from knowledge.config import ROOT


@dataclass(frozen=True)
class Catalog:
    """One body of knowledge. It says what to search; access groups say what a user may see."""

    name: str
    description: str  # agents and Claude read this, in the MCP instructions and every prompt
    folder: Path  # its own folder: ingesting deletes the catalog's documents that aren't in there
    title: str = ""  # what people see, in the UI's menu and on each result. Empty means the name.
    # Who may see what, by path inside the folder. The first match wins; everything else is open to everyone.
    access_rules: dict[str, list[str]] = field(default_factory=dict)
    # (regex, replacement) pairs for markup only this catalog uses. They run on Markdown before the general cleanup.
    cleanup: tuple[tuple[str, str], ...] = ()
    okf: bool = False  # an OKF bundle: only concepts are documents, not index.md, log.md, or files without a `type`


# Every folder in here with an index.md is an OKF bundle, and becomes a catalog named after the folder.
OKF_FOLDER = ROOT / "data/raw/okf"
FRONT_MATTER = re.compile(r"---\n(.*?)\n---\n", re.S)


def front_matter(text: str) -> dict:
    """The YAML block at the top of a Markdown file, between two --- lines. Empty if there is none."""
    found = FRONT_MATTER.match(text)
    return (yaml.safe_load(found[1]) or {}) if found else {}


def okf_catalogs() -> list[Catalog]:
    """A bundle describes itself in the front matter of its root index.md, so it needs no entry below."""
    catalogs = []
    for index in sorted(OKF_FOLDER.glob("*/index.md")):
        front = front_matter(index.read_text())
        title = str(front.get("title") or index.parent.name).strip()
        description = f"{title}: {str(front.get('description') or '').strip()}".strip(": ")
        catalogs.append(Catalog(index.parent.name, description, index.parent, title=title, okf=True))
    return catalogs


_catalogs = [
    Catalog(
        name="company",
        title="Company",
        description="How GitLab the company works: its handbook (people, benefits, finance, legal, hiring, leadership), "
        "its legal pages, and its fiscal year 2026 annual report (10-K). "
        "It does not cover the GitLab product, its pricing, or other companies.",
        folder=ROOT / "data/raw/corpus",
        # The handbook is public, so these restrictions are made up for practice.
        access_rules={
            "markdown/total-rewards/compensation/": ["people"],
            "markdown/people-group/people-business-partners/": ["people"],
            "markdown/people-group/people-compliance/": ["people"],
            "markdown/people-group/people-ops-tech-analytics/": ["people"],
            "markdown/finance/financial-planning-and-analysis/": ["finance"],
            "markdown/finance/accounting/": ["finance"],
            "markdown/finance/internal-audit/": ["finance"],
            "markdown/finance/tax/": ["finance"],
        },
    ),
    Catalog(
        name="gitlab-docs",
        title="GitLab docs",
        description="How to use GitLab the product, version 19.6: its docs on projects, groups, issues, merge requests, "
        "CI/CD, security, and subscriptions. They do not cover installing or administering GitLab, its API reference, "
        "or how the company itself works.",
        folder=ROOT / "data/raw/gitlab-docs",
        # The general cleanup deletes all of these without an error. To see the effect of a change, compare
        # `parse(path)` with `parse(path, catalog.cleanup)` before loading it with --force.
        cleanup=(
            # Button and menu names: {{< ui text="Runners|Delete runner" >}}. The part before | is for translators.
            (r'\{\{< (?:external-)?ui text="(?:[^"|]*\|)?([^"]*)" >\}\}', r"\1"),
            (r'\{\{< glossary-tooltip text="([^"]*)" >\}\}', r"\1"),
            (r"\{\{< yes >\}\}", "Yes"),
            (r"\{\{< no >\}\}", "No"),
            (r'\{\{< icon name="([^"]*)" >\}\}', r"\1 icon"),
            (r"</li>", "; "),  # lists in table cells: otherwise the last word of one item joins the first of the next
            (r"<sup>", "^"),  # otherwise version 3.11 with footnote 7 becomes 3.117
            # <username> and <<EOF in code look like HTML tags, and the general cleanup deletes up to the next >, even
            # paragraphs later. This escapes every < that doesn't start a real tag. The cleanup turns it back at the end.
            (
                r"<(?=/?[a-zA-Z])(?!/?(?:a|b|br|code|dd|details|div|dl|dt|em|figcaption|figure|h[1-6]|hr|i|iframe|img|kbd|li|ol|p|pre"
                r"|script|small|span|strong|style|sub|summary|sup|svg|table|tbody|td|th|thead|tr|ul|video)\b)",
                "&lt;",
            ),
        ),
    ),
    *okf_catalogs(),
]
CATALOGS = {catalog.name: catalog for catalog in _catalogs}
ALL_CATALOGS = list(CATALOGS)  # what a search covers unless told otherwise


def describe(catalogs: list[str]) -> str:
    """The list of catalogs, as prompts show it."""
    return "\n".join(f"- {name}: {CATALOGS[name].description}" for name in catalogs)
