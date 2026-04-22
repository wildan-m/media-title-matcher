from media_matcher.generate import CatalogEntry, token_prefix_block
from media_matcher.normalize import normalize_title
from media_matcher.pipeline import match_row
from media_matcher.profiles import load_profile


def _entry(id_: int, category: str, title: str, attributes: dict) -> CatalogEntry:
    profile = load_profile(category)
    n = normalize_title(title, profile.get("normalize", {}))
    return CatalogEntry(id=id_, category=category, title=title, normalized=n, attributes=attributes)


def test_blocking_narrows_catalog():
    catalog = [
        _entry(1, "movie", "The Lord of the Rings: The Fellowship of the Ring", {"year": 2001, "runtime_minutes": 228}),
        _entry(2, "movie", "Pirates of the Caribbean: The Curse of the Black Pearl", {"year": 2003, "runtime_minutes": 143}),
        _entry(3, "movie", "Inception", {"year": 2010, "runtime_minutes": 148}),
    ]
    profile = load_profile("movie")
    query = normalize_title("Lord of the Rings Fellowship Extended Ed.", profile["normalize"])
    candidates = token_prefix_block(query, catalog)
    assert any(c.id == 1 for c in candidates)


def test_top_match_ranks_correct_movie():
    catalog = [
        _entry(1, "movie", "The Lord of the Rings: The Fellowship of the Ring", {"year": 2001, "runtime_minutes": 228}),
        _entry(2, "movie", "The Lord of the Rings: The Two Towers", {"year": 2002, "runtime_minutes": 235}),
        _entry(3, "movie", "The Hobbit: An Unexpected Journey", {"year": 2012, "runtime_minutes": 169}),
    ]
    row = {"category": "movie", "title": "Lord of the Rings - Fellowship (Extended Ed.)", "year": 2001, "runtime_minutes": 228}
    result = match_row(row, catalog)
    assert result.top is not None
    assert result.top.entry.id == 1
    assert result.route in ("auto_accept", "needs_review")


def test_override_memory_short_circuits_scoring():
    catalog = [
        _entry(1, "movie", "The Lord of the Rings: The Fellowship of the Ring", {"year": 2001, "runtime_minutes": 228}),
        _entry(2, "movie", "The Lord of the Rings: The Two Towers", {"year": 2002, "runtime_minutes": 235}),
    ]

    def lookup(category, fingerprint):
        if "fellowship" in fingerprint:
            return catalog[0]
        return None

    row = {"category": "movie", "title": "LOTR Fellowship", "year": 2001}
    result = match_row(row, catalog, override_lookup=lookup)
    assert result.override_applied
    assert result.top.entry.id == 1


def test_tv_profile_uses_network_field():
    catalog = [
        _entry(10, "tv_series", "The Office", {"first_air_year": 2005, "network": "NBC"}),
        _entry(11, "tv_series", "The Office", {"first_air_year": 2001, "network": "BBC"}),
    ]
    row = {"category": "tv_series", "title": "The Office", "first_air_year": 2005, "network": "NBC"}
    result = match_row(row, catalog)
    assert result.top.entry.id == 10


def test_explainability_includes_per_feature_scores():
    catalog = [
        _entry(1, "movie", "Inception", {"year": 2010, "runtime_minutes": 148}),
    ]
    row = {"category": "movie", "title": "Inception", "year": 2010, "runtime_minutes": 148}
    result = match_row(row, catalog)
    explained = result.top.explain()
    feature_names = {f["name"] for f in explained["features"]}
    assert "title_similarity" in feature_names
    assert "year_match" in feature_names
    assert "runtime_match" in feature_names
