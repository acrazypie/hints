import math

from app.recommender import (
    Source,
    add_liked_sources,
    normalise,
    score_candidates,
    source_weight,
    top_sources,
)


def lib(*pairs):
    return [{"key": normalise(n), "name": n, "tracks": t} for n, t in pairs]


def test_normalise_ignores_case_and_extra_spaces():
    assert normalise("  Radiohead ") == normalise("radiohead")
    assert normalise("Sigur   Rós") == "sigur rós"


def test_source_weight_is_log_of_one_plus_tracks():
    assert source_weight(0) == 0
    assert math.isclose(source_weight(9), math.log(10))


def test_top_sources_takes_highest_track_counts():
    library = lib(("A", 3), ("B", 10), ("C", 7))
    names = [s.name for s in top_sources(library, top_n=2)]
    assert names == ["B", "C"]


def test_candidates_suggested_by_several_artists_rank_higher():
    sources = [Source("a", "A", 1.0), Source("b", "B", 1.0)]
    similar = {
        "a": [{"name": "X", "match": 0.5}, {"name": "Y", "match": 0.9}],
        "b": [{"name": "X", "match": 0.5}],
    }
    ranked = score_candidates(sources, similar, library_keys=set(), excluded_keys=set())
    assert [c["name"] for c in ranked] == ["X", "Y"]
    assert ranked[0]["score"] == 1.0
    assert sorted(ranked[0]["reasons"]) == ["A", "B"]


def test_library_artists_are_never_recommended():
    sources = [Source("a", "A", 1.0)]
    similar = {"a": [{"name": "Known", "match": 0.9}, {"name": "New", "match": 0.1}]}
    ranked = score_candidates(sources, similar, library_keys={"known"}, excluded_keys=set())
    assert [c["name"] for c in ranked] == ["New"]


def test_dismissed_artists_are_excluded_permanently():
    sources = [Source("a", "A", 1.0)]
    similar = {"a": [{"name": "Nope", "match": 0.9}, {"name": "Yes", "match": 0.1}]}
    ranked = score_candidates(sources, similar, library_keys=set(), excluded_keys={"nope"})
    assert [c["name"] for c in ranked] == ["Yes"]


def test_source_weight_scales_the_score():
    sources = [Source("big", "Big", 2.0), Source("small", "Small", 0.5)]
    similar = {
        "big": [{"name": "X", "match": 0.5}],
        "small": [{"name": "Y", "match": 0.5}],
    }
    ranked = score_candidates(sources, similar, set(), set())
    assert ranked[0]["name"] == "X"
    assert ranked[0]["score"] == 1.0
    assert ranked[1]["score"] == 0.25


def test_liked_artist_becomes_source_with_median_weight():
    sources = [Source("a", "A", 1.0), Source("b", "B", 2.0), Source("c", "C", 9.0)]
    liked = [{"key": "liked", "name": "Liked"}]
    boosted = add_liked_sources(sources, liked)
    assert boosted[-1].key == "liked"
    assert boosted[-1].weight == 2.0  # median of 1, 2, 9


def test_liked_source_already_in_library_is_not_duplicated():
    sources = [Source("a", "A", 1.0)]
    assert len(add_liked_sources(sources, [{"key": "a", "name": "A"}])) == 1


def test_no_library_sources_means_no_liked_boost():
    assert add_liked_sources([], [{"key": "liked", "name": "Liked"}]) == []


def test_self_and_empty_names_are_skipped():
    sources = [Source("a", "A", 1.0)]
    similar = {"a": [{"name": "A", "match": 1.0}, {"name": "  ", "match": 1.0}]}
    assert score_candidates(sources, similar, set(), set()) == []
