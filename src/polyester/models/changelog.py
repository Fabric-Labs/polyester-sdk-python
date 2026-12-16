from __future__ import annotations

import json
import re
from datetime import datetime
from typing import Any

import msgspec

# Change category labels. A category newer than this SDK reads as its number,
# for example "9".
CHANGELOG_CATEGORY_BREAKING_CHANGE = "breaking_change"
CHANGELOG_CATEGORY_NEW_FEATURE = "new_feature"
CHANGELOG_CATEGORY_IMPROVEMENT = "improvement"
CHANGELOG_CATEGORY_BUG_FIX = "bug_fix"

# Audience labels: "all_users", "traders", "market_makers", "developers".
# Surface labels: "trading", "funding", "accounts", "api", "explorer",
# "documentation", "platform", "market_data", "quickswap", "rewards",
# "assistant", "trading_bots". Values newer than this SDK read as numbers.

# Environment labels. An environment newer than this SDK reads as its number.
CHANGELOG_ENVIRONMENT_DEVNET = "devnet"
CHANGELOG_ENVIRONMENT_TESTNET = "testnet"
CHANGELOG_ENVIRONMENT_MAINNET = "mainnet"

# Change availability labels: how one change of a release differs from its
# release in one environment. A value newer than this SDK reads as its number.
# "ahead": available there while its release is still pending there.
CHANGELOG_AVAILABILITY_AHEAD = "ahead"
# "pending": not yet available there although its release is live there.
CHANGELOG_AVAILABILITY_PENDING = "pending"
# "unavailable": not available there for now, whatever its release's status.
CHANGELOG_AVAILABILITY_UNAVAILABLE = "unavailable"


class ChangelogEnvironmentStatus(msgspec.Struct, kw_only=True, omit_defaults=True):
    """Whether a release is live in one environment.

    ``environment`` is an environment label (``"devnet"``); ``live_at`` is
    when the release went live there, ``None`` while it is pending there.
    """

    environment: str = ""
    live_at: datetime | None = None


class ChangelogChangeException(msgspec.Struct, kw_only=True, omit_defaults=True):
    """The status of one change in one environment where it differs from its
    release's status.

    ``environment`` is an environment label, ``availability`` an availability
    label (``"ahead"``, ``"pending"``, ``"unavailable"``). ``live_at`` is when
    the change became available there: set for ``"ahead"`` only, ``None``
    otherwise.
    """

    environment: str = ""
    availability: str = ""
    live_at: datetime | None = None


class ChangelogChange(msgspec.Struct, kw_only=True, omit_defaults=True):
    """One product change in a changelog post.

    ``id`` is the change's public ID (``chg_`` and base58).
    """

    id: str = ""
    title: str = ""
    summary: str = ""
    details: str | None = None
    category: str = ""
    action_required: bool = False
    migration_guidance: str | None = None
    audiences: list[str] = msgspec.field(default_factory=list)
    surfaces: list[str] = msgspec.field(default_factory=list)
    environment_exceptions: list[ChangelogChangeException] = msgspec.field(default_factory=list)
    """Environments, any of them and not only the one the client points at,
    where this change differs from its release's status, for example a change
    already available on testnet before its release reaches testnet. Empty
    outside release posts and when the change follows its release
    everywhere."""


class ChangelogSection(msgspec.Struct, kw_only=True, omit_defaults=True):
    """A post's changes under one heading.

    ``surface`` is the product area the section covers, as a surface label
    (``"market_data"``), or ``""`` for a section not tied to one area, such as
    the changes that need your attention. It does not change which changes a
    ``list_changes`` surface filter matches: each change keeps its own
    ``surfaces``.
    """

    heading: str = ""
    summary: str | None = None
    surface: str = ""
    changes: list[ChangelogChange] = msgspec.field(default_factory=list)


_U32_MAX = 2**32 - 1
_DECIMAL = re.compile(r"[0-9]+")


class ChangelogPostArtwork(msgspec.Struct, kw_only=True, omit_defaults=True):
    """A release post's banner artwork.

    Draw ``document_json`` when it is set and can be drawn, otherwise the
    preset ``preset_id`` with ``seed``; show ``image_url``, when set, until the
    artwork is drawn or when it cannot be, and use ``og_image_url``, when set,
    as the post's link-preview image. ``seed`` is the published decimal string
    (0 to 4294967295): :meth:`seed_u32` reads it as an integer.
    ``document_json`` is the artwork's scene document, a JSON object kept as
    the published text, its keys and numbers exactly as sent: :meth:`document`
    parses it. Each optional part is ``None`` when the post has none.
    """

    preset_id: str = ""
    seed: str = ""
    document_json: str | None = None
    image_url: str | None = None
    og_image_url: str | None = None

    def seed_u32(self) -> int:
        """``seed`` as an unsigned 32-bit integer.

        Raises ``ValueError`` for a seed that is not ASCII decimal digits
        alone (no sign, space or separator) or is past 4294967295.
        """
        seed = self.seed
        # Bounded before int(): a longer string of digits is out of range anyway.
        if len(seed) > 32 or _DECIMAL.fullmatch(seed) is None:
            raise ValueError(f"artwork seed {seed[:32]!r} is not an unsigned decimal integer")
        value = int(seed)
        if value > _U32_MAX:
            raise ValueError(f"artwork seed {seed!r} is past {_U32_MAX}")
        return value

    def document(self) -> Any:
        """``document_json`` parsed (``json.loads``), or ``None`` when the post
        sends none. Raises ``ValueError`` when it is not JSON."""
        if self.document_json is None:
            return None
        return json.loads(self.document_json)


class ChangelogPostSummary(msgspec.Struct, kw_only=True, omit_defaults=True):
    """A changelog post without its sections, with change counts by kind.

    ``slug`` is a release post's ``v<version>``, such as ``v0.94.9``, when
    ``release_version`` is set. Another post's slug is its coverage cutoff
    date, ``YYYY-MM-DD``, with a ``-2`` or ``-3`` suffix for a later post on
    the same day.

    A published post can be republished, for example to correct its copy or
    withdraw a change. Its ``slug`` and its changes' ``id`` values stay the
    same, and a republication does not move ``published_at``. ``revision``
    starts at 1 and increases with each republication, and ``updated_at`` is
    when the current revision was published. A server that predates
    revisions sends neither: ``revision`` reads 0 and ``updated_at`` ``None``.
    To follow edits, read a post again when its ``revision`` differs from the
    one you hold.

    ``published_at`` is the post's date in the environment the client reads.
    For a release post it is when the release went live there (that
    environment's ``live_at``), or the time of first publication while the
    release is still pending there; so it differs between environments and
    moves, without a new ``revision``, when the release goes live or its
    ``live_at`` changes later. Do not keep it as fixed: read it again with the
    post. Every other post keeps its time of first publication, and its
    ``updated_at`` equals ``published_at`` at revision 1. A release post's
    ``updated_at`` is independent of ``published_at`` and can be earlier or
    later. Posts are listed by ``published_at``, newest first.

    A release post announces one release: ``release_version`` (``"0.92.9"``)
    is set, its slug is ``v<release>`` and its content is the same in every
    environment, where it is listed even while its release is still pending.
    ``environments`` is the status of that release in each environment,
    devnet, testnet and mainnet in that order, and changes when the release
    goes live somewhere without a new ``revision``: compare the whole summary
    to notice it. ``deployment_group_slug`` names the deployment group that
    brought the release to this environment (see ``get_deployment_group``);
    it is ``None`` while the release is pending here. For any other post
    ``release_version`` and ``deployment_group_slug`` are ``None`` and
    ``environments`` is empty.

    ``artwork`` is a release post's banner (:class:`ChangelogPostArtwork`),
    on lists and single-post reads alike; ``None`` when the post has none. It
    can be set, replaced or removed without a new ``revision``: to follow it,
    compare the post's ``artwork``.
    """

    slug: str = ""
    title: str = ""
    introduction: str = ""
    published_at: datetime | None = None
    updated_at: datetime | None = None
    revision: int = 0
    coverage_cutoff: datetime | None = None
    change_count: int = 0
    breaking_change_count: int = 0
    action_required_count: int = 0
    new_feature_count: int = 0
    improvement_count: int = 0
    bug_fix_count: int = 0
    release_version: str | None = None
    environments: list[ChangelogEnvironmentStatus] = msgspec.field(default_factory=list)
    deployment_group_slug: str | None = None
    artwork: ChangelogPostArtwork | None = None


class ChangelogPost(msgspec.Struct, kw_only=True, omit_defaults=True):
    """One full changelog post at its current revision."""

    summary: ChangelogPostSummary
    sections: list[ChangelogSection] = msgspec.field(default_factory=list)


class ChangelogChangeEntry(msgspec.Struct, kw_only=True, omit_defaults=True):
    """One change with the post it was published in.

    ``published_at`` is the post's ``published_at``: for a release post, its
    live time in the environment read, which can move without a new revision
    (see :class:`ChangelogPostSummary`).
    """

    change: ChangelogChange
    post_slug: str = ""
    published_at: datetime | None = None
    section_heading: str = ""


class ChangelogPostsPage(msgspec.Struct, kw_only=True, omit_defaults=True):
    """One ``ListPosts`` page, newest post first."""

    posts: list[ChangelogPostSummary] = msgspec.field(default_factory=list)
    next_page_token: str = ""


class ChangelogChangesPage(msgspec.Struct, kw_only=True, omit_defaults=True):
    """One ``ListChanges`` page."""

    changes: list[ChangelogChangeEntry] = msgspec.field(default_factory=list)
    next_page_token: str = ""


class ChangelogDeploymentGroupPost(msgspec.Struct, kw_only=True, omit_defaults=True):
    """One published release post a deployment group brought.

    ``slug`` (``"v0.92.9"``) reads the post with ``get_post``;
    ``published_at`` is when the release went live in the environment read
    (its ``live_at``), or the post's first publication while the release is
    pending there, and can move without a new ``revision`` (see
    :class:`ChangelogPostSummary`). ``updated_at`` is when its current
    ``revision`` (from 1) was published, independent of ``published_at``.
    """

    slug: str = ""
    release_version: str = ""
    title: str = ""
    published_at: datetime | None = None
    revision: int = 0
    updated_at: datetime | None = None


class ChangelogDeploymentGroupSummary(msgspec.Struct, kw_only=True, omit_defaults=True):
    """One deployment group without its details.

    A deployment group is one deployment to the environment that raised its
    release version, bringing every release above the previous group's
    version up to and including its own. ``slug`` (``"testnet-v0.92.9"``) is
    its stable, shareable identifier; ``environment`` an environment label;
    ``occurred_at`` when the deployment ran; ``release_version`` its own,
    highest release; ``release_tag`` (``"v0.92.9"``) ``None`` when unknown;
    ``previous_release_version`` ``None`` for the first group. ``versions``
    lists every release it brought, ascending, and ``posts`` the published
    release posts among them, ascending by release.
    """

    slug: str = ""
    environment: str = ""
    occurred_at: datetime | None = None
    release_version: str = ""
    release_tag: str | None = None
    previous_release_version: str | None = None
    versions: list[str] = msgspec.field(default_factory=list)
    posts: list[ChangelogDeploymentGroupPost] = msgspec.field(default_factory=list)


class ChangelogDeploymentGroupAttention(msgspec.Struct, kw_only=True, omit_defaults=True):
    """One change of a deployment group that needs attention: breaking, or
    with ``action_required``, as in the release post ``post_slug``."""

    post_slug: str = ""
    release_version: str = ""
    change: ChangelogChange = msgspec.field(default_factory=ChangelogChange)


class ChangelogDeploymentGroupHighlight(msgspec.Struct, kw_only=True, omit_defaults=True):
    """One highlight of a release post in a deployment group; ``text`` is
    inline Markdown."""

    post_slug: str = ""
    release_version: str = ""
    text: str = ""


class ChangelogDeploymentGroup(msgspec.Struct, kw_only=True, omit_defaults=True):
    """One complete deployment group.

    ``attention`` lists the breaking changes and the changes that require
    action across the group's posts, in post order (ascending release), then
    section and change order; ``highlights`` the posts' highlights, in post
    order.
    """

    summary: ChangelogDeploymentGroupSummary
    attention: list[ChangelogDeploymentGroupAttention] = msgspec.field(default_factory=list)
    highlights: list[ChangelogDeploymentGroupHighlight] = msgspec.field(default_factory=list)


class ChangelogDeploymentGroupsPage(msgspec.Struct, kw_only=True, omit_defaults=True):
    """One ``ListDeploymentGroups`` page, newest deployment first."""

    groups: list[ChangelogDeploymentGroupSummary] = msgspec.field(default_factory=list)
    next_page_token: str = ""
