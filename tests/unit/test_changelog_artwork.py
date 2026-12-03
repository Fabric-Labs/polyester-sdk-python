"""A release post's banner artwork, on lists and single-post reads.

``ChangelogPostSummary.artwork`` is ``None`` when the post has none. Its
``seed`` stays the published decimal string (``seed_u32()`` reads it as an
unsigned 32-bit integer) and ``document_json`` the published text
(``document()`` parses it).
"""

from __future__ import annotations

import json

import pytest

from polyester.codecs.decode.changelog import (
    changelog_post_from_proto,
    changelog_posts_page_from_proto,
)
from polyester.gen.changelog.v1 import changelog_pb2 as pb

DOCUMENT = (
    '{"version":1,"name":"Vortex","layers":[{"x":0.10000000000000001,"n":12345678901234567890}]}'
)


def _summary(artwork: pb.PostArtwork | None = None) -> pb.PostSummary:
    summary = pb.PostSummary(slug="v0.94.3", title="0.94.3", release_version="0.94.3")
    if artwork is not None:
        summary.artwork.CopyFrom(artwork)
    return summary


FULL = pb.PostArtwork(
    preset_id="vortex",
    seed="42",
    document_json=DOCUMENT,
    image_url="https://example.com/banner.png",
    og_image_url="https://example.com/og.png",
)


def test_lists_and_single_post_reads_carry_the_artwork() -> None:
    page = changelog_posts_page_from_proto(pb.ListPostsResponse(posts=[_summary(FULL)]))
    post = changelog_post_from_proto(pb.GetPostResponse(post=pb.Post(summary=_summary(FULL))))
    for artwork in (page.posts[0].artwork, post.summary.artwork):
        assert artwork is not None
        assert (artwork.preset_id, artwork.seed) == ("vortex", "42")
        # Kept verbatim: its keys and numbers exactly as published.
        assert artwork.document_json == DOCUMENT
        assert artwork.image_url == "https://example.com/banner.png"
        assert artwork.og_image_url == "https://example.com/og.png"


def test_a_post_without_artwork_reads_none() -> None:
    page = changelog_posts_page_from_proto(pb.ListPostsResponse(posts=[_summary()]))
    assert page.posts[0].artwork is None


def test_optional_parts_left_out_read_none() -> None:
    artwork = pb.PostArtwork(preset_id="vortex", seed="0")
    decoded = (
        changelog_posts_page_from_proto(pb.ListPostsResponse(posts=[_summary(artwork)]))
        .posts[0]
        .artwork
    )
    assert decoded is not None
    assert (decoded.document_json, decoded.image_url, decoded.og_image_url) == (None, None, None)
    assert decoded.document() is None
    assert decoded.seed_u32() == 0


def test_an_empty_document_json_that_is_sent_is_kept() -> None:
    artwork = pb.PostArtwork(preset_id="vortex", seed="1", document_json="")
    decoded = (
        changelog_posts_page_from_proto(pb.ListPostsResponse(posts=[_summary(artwork)]))
        .posts[0]
        .artwork
    )
    assert decoded is not None and decoded.document_json == ""


def test_document_parses_the_published_json() -> None:
    artwork = (
        changelog_posts_page_from_proto(pb.ListPostsResponse(posts=[_summary(FULL)]))
        .posts[0]
        .artwork
    )
    assert artwork is not None
    document = artwork.document()
    assert document == json.loads(DOCUMENT)
    assert document["layers"][0]["n"] == 12345678901234567890


def test_a_document_that_is_not_json_raises() -> None:
    artwork = pb.PostArtwork(preset_id="vortex", seed="1", document_json="{not json")
    decoded = (
        changelog_posts_page_from_proto(pb.ListPostsResponse(posts=[_summary(artwork)]))
        .posts[0]
        .artwork
    )
    assert decoded is not None
    with pytest.raises(ValueError):
        decoded.document()


@pytest.mark.parametrize(
    ("seed", "value"), [("0", 0), ("42", 42), ("4294967295", 2**32 - 1), ("007", 7)]
)
def test_seed_u32_reads_the_decimal_seed(seed: str, value: int) -> None:
    artwork = pb.PostArtwork(preset_id="vortex", seed=seed)
    decoded = (
        changelog_posts_page_from_proto(pb.ListPostsResponse(posts=[_summary(artwork)]))
        .posts[0]
        .artwork
    )
    assert decoded is not None
    assert decoded.seed == seed
    assert decoded.seed_u32() == value


@pytest.mark.parametrize(
    "seed", ["", "4294967296", "-1", "+1", " 1", "1 ", "1.0", "0x10", "1_000", "１", "abc"]
)
def test_seed_u32_refuses_a_seed_that_is_not_a_u32_decimal(seed: str) -> None:
    artwork = pb.PostArtwork(preset_id="vortex", seed=seed)
    decoded = (
        changelog_posts_page_from_proto(pb.ListPostsResponse(posts=[_summary(artwork)]))
        .posts[0]
        .artwork
    )
    assert decoded is not None
    assert decoded.seed == seed
    with pytest.raises(ValueError, match="seed"):
        decoded.seed_u32()
