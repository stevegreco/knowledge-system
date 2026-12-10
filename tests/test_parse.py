from knowledge.parse import parse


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
