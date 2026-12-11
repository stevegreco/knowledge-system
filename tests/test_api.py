"""What the API accepts. No server, no database, and no API calls."""

import pytest
from pydantic import ValidationError

from knowledge.api import SearchRequest, get_catalogs
from knowledge.catalogs import ALL_CATALOGS


def test_a_search_covers_every_catalog_unless_told_otherwise():
    assert SearchRequest(question="q").catalogs == ALL_CATALOGS
    assert SearchRequest(question="q", catalogs=["company"]).catalogs == ["company"]


@pytest.mark.parametrize("catalogs", [["secrets"], ["company", "secrets"], [], "company"])
def test_an_unknown_or_empty_choice_is_rejected(catalogs):
    with pytest.raises(ValidationError):
        SearchRequest(question="q", catalogs=catalogs)


def test_the_catalog_list_names_every_catalog_with_a_title():
    listed = get_catalogs()
    assert [c.name for c in listed] == ALL_CATALOGS
    assert all(c.title for c in listed)
