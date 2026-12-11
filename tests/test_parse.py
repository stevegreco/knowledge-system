from knowledge.catalogs import CATALOGS
from knowledge.parse import concept_links, concept_metadata, parse


def test_markdown_keeps_words_and_drops_markup(tmp_path):
    page = tmp_path / "page.md"
    page.write_text(
        '---\ntitle: "Travel"\n---\n'
        '{{% alert title="Controlled" color="danger" %}}Ask first.{{% /alert %}}\n'
        "## Hotels {#hotels}\n"
        "See [the policy](/handbook/x).<br>\n\n"
        "| City | Limit |\n| --- | --- |\n| Paris | $300 |\n| Rome | $250 |\n"
    )
    parsed = parse(page)
    assert parsed.title == "Travel"
    assert "Controlled" in parsed.text and "Ask first." in parsed.text
    assert "## Hotels\n" in parsed.text
    assert "See the policy." in parsed.text
    assert "City: Rome; Limit: $250" in parsed.text
    assert "{{" not in parsed.text and "/handbook" not in parsed.text


def test_a_catalogs_own_cleanup_runs_before_the_general_one(tmp_path):
    page = tmp_path / "page.md"
    page.write_text('Select {{< button "Save" >}}.')
    assert parse(page).text == "Select ."
    assert parse(page, ((r'\{\{< button "(.*?)" >\}\}', r"\1"),)).text == "Select Save."


def test_gitlab_docs_keep_what_the_general_cleanup_would_delete(tmp_path):
    page = tmp_path / "page.md"
    page.write_text(
        'Select {{< ui text="Runners|Delete runner" >}} ({{< icon name="remove" >}}), then {{< ui text="Save" >}}.\n\n'
        '| Role | Push | Notes |\n| --- | --- | --- |\n| Guest | {{< no >}} | <ul><li>Ask {{< ui text="Roles\\|Owner" >}}</li><li>Wait</li></ul> |\n'
        "| Owner | {{< yes >}} | Python 3.11<sup>7</sup> |\n\n"
        "Run `login <username> <token>`.\n\n```shell\ncat <<EOF\nhello\nEOF\n```\n\nThis paragraph stays. Press <kbd>Control</kbd>+<kbd>b</kbd> -> bold.\n"
    )
    text = parse(page, CATALOGS["gitlab-docs"].cleanup).text
    assert "Select Delete runner (remove icon), then Save." in text
    assert "Role: Guest; Push: No; Notes: Ask Owner; Wait;" in text
    assert "Role: Owner; Push: Yes; Notes: Python 3.11^7" in text
    assert "`login <username> <token>`" in text
    assert "cat <<EOF\nhello\nEOF" in text and "This paragraph stays. Press Control+b -> bold." in text


def test_okf_concept_metadata_resolves_its_replacement_and_keeps_sources(tmp_path):
    (tmp_path / "security").mkdir()
    (tmp_path / "security/new.md").write_text('---\ntype: "RFC"\ntitle: "TLS 1.3"\n---\n# TLS 1.3\n')
    old = tmp_path / "security/old.md"
    old.write_text(
        '---\ntype: "RFC"\nstatus: "deprecated"\nsuperseded_by: "/security/new.md"\n'
        'sources:\n  resource: "https://example.org/rfc"\n---\n# TLS 1.2\n'  # one source, not in a list: OKF allows it
    )
    assert concept_metadata(old, tmp_path) == {
        "type": "RFC",
        "description": "",
        "status": "deprecated",
        "sources": [{"title": "https://example.org/rfc", "resource": "https://example.org/rfc"}],
        "superseded_by": {"path": "security/new.md", "title": "TLS 1.3"},
    }
    assert concept_metadata(tmp_path / "security/new.md", tmp_path) == {"type": "RFC", "description": "", "status": "stable", "sources": []}


def test_okf_links_resolve_from_the_root_or_the_file_and_skip_the_web(tmp_path):
    (tmp_path / "missions").mkdir()
    page = tmp_path / "missions/challenger.md"
    page.write_text(
        '---\ntype: "Mission"\nsuperseded_by: "/not-a-link.md"\n---\n'
        "- [joint](/subsystems/joint.md)\n- [columbia](columbia.md#cause)\n- [again](../subsystems/joint.md)\n"
        "- [nasa](https://nasa.gov/x.md)\n- [[wiki]]\n- [self](challenger.md)\n- [out](../../outside.md)\n"
    )
    assert concept_links(page, tmp_path) == ["subsystems/joint.md", "missions/columbia.md"]


def test_front_matter_is_yaml_and_empty_when_missing():
    from knowledge.catalogs import front_matter

    assert front_matter('---\ntitle: "Zeus: king"\ntype: deity\nsources:\n  - resource: x\n---\nBody') == {
        "title": "Zeus: king", "type": "deity", "sources": [{"resource": "x"}]
    }
    assert front_matter("# No front matter\n---\ntype: x\n---\n") == {}
    assert front_matter("---\n---\n") == {}
