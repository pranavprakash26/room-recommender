"""Domain models for user-supplied room inputs.

Room type, dimensions, budget, and style used to travel through the app
as loose strings and floats, validated (if at all) by whichever widget
collected them. That meant the ranking code silently accepted nonsense
-- a negative budget, a ``NaN`` room width, an unknown style that matches
nothing in the catalog -- and returned an empty or misleading result
instead of an error the user could act on.

:class:`RoomInputs` is the single validation point. It normalizes the
spellings a UI or API client might send (``"Living Room"``,
``"living-room"``, ``"Modern"``) to the canonical values used by the
catalog, rejects non-finite or non-positive numbers, and can check the
values against the configured bounds in :mod:`config`. Every caller --
Streamlit today, the planned HTTP API later -- gets the same rules.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from config import Settings

# Canonical values, matching data/catalog.csv. "both" is a catalog-side
# room_type (an item that suits either room), never a user input.
ROOM_TYPES = ("bedroom", "living_room")

# Furniture categories, shared by the catalog loader (which rejects rows
# outside this set) and by the existing-furniture input below (which
# rejects categories the recommender would not know how to exclude).
# A new category is a deliberate product decision: it also needs a
# priority in recommend.py.
CATEGORIES = (
    "armchair",
    "bed",
    "bookshelf",
    "coffee_table",
    "desk",
    "desk_chair",
    "dresser",
    "floor_lamp",
    "loveseat",
    "nightstand",
    "rug",
    "side_table",
    "sofa",
    "tv_stand",
)
STYLES = (
    "modern",
    "minimalist",
    "scandinavian",
    "industrial",
    "bohemian",
    "traditional",
)


def _normalize(value: object, field: str) -> str:
    if not isinstance(value, str):
        raise ValueError(f"{field} must be a string, got {type(value).__name__}")
    return "_".join(value.strip().lower().replace("-", " ").split())


def _positive_finite(value: object, field: str) -> float:
    # bool is a subclass of int; True is not a room dimension.
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{field} must be a number, got {type(value).__name__}")
    number = float(value)
    if not math.isfinite(number):
        raise ValueError(f"{field} must be a finite number, got {value!r}")
    if number <= 0:
        raise ValueError(f"{field} must be positive, got {value!r}")
    return number


def _existing_categories(value: object) -> tuple[str, ...]:
    """Normalize the categories the user already owns.

    Accepts any collection of category names in UI/API spellings
    (``"Coffee Table"``, ``"tv-stand"``) and returns them deduplicated
    in first-seen order. A bare string is rejected rather than treated
    as a collection of characters: ``"sofa"`` is the classic caller
    mistake, and silently excluding nothing would be worse than an
    error naming the field. Unknown categories are rejected for the
    same reason -- a typo like ``"soffa"`` must not quietly fail to
    exclude the sofa the user already has.
    """
    if isinstance(value, (str, bytes)):
        raise ValueError(
            "existing_categories must be a collection of category names, "
            f"not a single string, got {value!r}"
        )
    try:
        entries = list(value)  # type: ignore[arg-type]
    except TypeError:
        raise ValueError(
            "existing_categories must be a collection of category names, "
            f"got {type(value).__name__}"
        ) from None
    normalized: list[str] = []
    for entry in entries:
        category = _normalize(entry, "existing_categories")
        if category not in CATEGORIES:
            raise ValueError(
                f"existing_categories must contain only known categories "
                f"({', '.join(CATEGORIES)}), got {entry!r}"
            )
        if category not in normalized:
            normalized.append(category)
    return tuple(normalized)


@dataclass(frozen=True)
class RoomInputs:
    """Validated, normalized room description from the user.

    Construction either succeeds with values the rest of the system can
    trust, or raises ``ValueError`` naming the offending field. The
    dataclass is frozen so a validated instance cannot drift back into
    an invalid state after the check.
    """

    room_type: str
    room_length_ft: float
    room_width_ft: float
    budget: float
    preferred_style: str
    # Categories already in the room; the recommender excludes them so
    # the budget goes to pieces the user actually needs.
    existing_categories: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        room_type = _normalize(self.room_type, "room_type")
        if room_type not in ROOM_TYPES:
            raise ValueError(
                f"room_type must be one of {', '.join(ROOM_TYPES)}, "
                f"got {self.room_type!r}"
            )
        style = _normalize(self.preferred_style, "preferred_style")
        if style not in STYLES:
            raise ValueError(
                f"preferred_style must be one of {', '.join(STYLES)}, "
                f"got {self.preferred_style!r}"
            )
        object.__setattr__(self, "room_type", room_type)
        object.__setattr__(self, "preferred_style", style)
        object.__setattr__(
            self, "room_length_ft", _positive_finite(self.room_length_ft, "room_length_ft")
        )
        object.__setattr__(
            self, "room_width_ft", _positive_finite(self.room_width_ft, "room_width_ft")
        )
        object.__setattr__(self, "budget", _positive_finite(self.budget, "budget"))
        object.__setattr__(
            self, "existing_categories", _existing_categories(self.existing_categories)
        )

    @property
    def area_sq_ft(self) -> float:
        return self.room_length_ft * self.room_width_ft

    def check_bounds(self, settings: "Settings") -> "RoomInputs":
        """Reject values outside the configured room/budget bounds.

        The model itself only enforces sanity (positive, finite, known
        room/style); the product limits live in :class:`config.Settings`
        so they can be tuned per deployment without code changes.
        Returns ``self`` so callers can chain construction and checking.
        """
        for field in ("room_length_ft", "room_width_ft"):
            value = getattr(self, field)
            if not settings.min_room_ft <= value <= settings.max_room_ft:
                raise ValueError(
                    f"{field} must be between {settings.min_room_ft:g} and "
                    f"{settings.max_room_ft:g} ft, got {value:g}"
                )
        if not settings.min_budget <= self.budget <= settings.max_budget:
            raise ValueError(
                f"budget must be between ${settings.min_budget:,.0f} and "
                f"${settings.max_budget:,.0f}, got ${self.budget:,.0f}"
            )
        return self
