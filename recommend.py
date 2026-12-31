"""The version-1 rule-based recommender.

Version 1 ranks catalog items with transparent scoring. The feedback
collected by the app can later train a ranking model, which should only
replace this baseline if it beats it on held-out rooms.

Catalog loading lives in :mod:`catalog`, which validates the CSV
against a schema before any item reaches the ranking code.
``load_catalog`` is re-exported here for existing callers.
"""

from dataclasses import dataclass

from catalog import load_catalog
from fit_rules import (
    DEFAULT_CLEARANCE_FT,
    FurnitureItem,
    passes_hard_rules,
    validate_clearance,
)
from models import RoomInputs

__all__ = [
    "ESSENTIAL_CATEGORY_GROUPS",
    "Recommendation",
    "ScoreBreakdown",
    "load_catalog",
    "recommend",
    "score_breakdown",
    "score_item",
]

# Essential-category bonus per room type, added to the score breakdown
# so the visible score explains the ranking order. A bed in a bedroom
# and primary seating in a living room matter more than a lamp.
CATEGORY_POINTS: dict[str, dict[str, float]] = {
    "bedroom": {
        "bed": 60,
        "nightstand": 40,
        "dresser": 36,
        "rug": 24,
        "desk": 20,
        "desk_chair": 16,
        "bookshelf": 12,
        "floor_lamp": 8,
    },
    "living_room": {
        "sofa": 60,
        "loveseat": 48,
        "coffee_table": 40,
        "tv_stand": 32,
        "armchair": 28,
        "rug": 24,
        "side_table": 16,
        "bookshelf": 12,
        "floor_lamp": 8,
        "desk": 0,
        "desk_chair": 0,
    },
}

# The categories a room plan should cover before optional extras, in
# priority order. Each entry is a group of interchangeable categories:
# a sofa and a loveseat fill the same primary-seating slot, so picking
# one covers the group (and blocks the other, for diversity).
ESSENTIAL_CATEGORY_GROUPS: dict[str, tuple[tuple[str, ...], ...]] = {
    "bedroom": (("bed",), ("nightstand",), ("dresser",)),
    "living_room": (("sofa", "loveseat"), ("coffee_table",), ("tv_stand",)),
}


@dataclass(frozen=True)
class ScoreBreakdown:
    """The points behind one ranking score, component by component.

    Ranking used to add a category-priority bonus during sorting that
    never appeared in ``Recommendation.score``, so the number a user
    (or a future API client) saw could not explain the order. Keeping
    every component here makes ``total`` the exact value items are
    sorted by, and each component can be shown or logged on its own.
    """

    base_points: float
    style_points: float
    budget_points: float
    footprint_points: float
    category_points: float = 0.0

    @property
    def total(self) -> float:
        return round(
            self.base_points
            + self.style_points
            + self.budget_points
            + self.footprint_points
            + self.category_points,
            2,
        )

    def as_dict(self) -> dict[str, float]:
        """JSON-ready view, e.g. for the future API or feedback log."""
        return {
            "base": self.base_points,
            "style": self.style_points,
            "budget": self.budget_points,
            "footprint": self.footprint_points,
            "category": self.category_points,
            "total": self.total,
        }

    def explain(self) -> list[str]:
        """Human-readable lines for the components that moved the score."""
        lines = [f"Base score: {self.base_points:+.1f}"]
        labels = (
            ("Style match", self.style_points),
            ("Budget headroom", self.budget_points),
            ("Footprint for the room size", self.footprint_points),
            ("Essential category for this room", self.category_points),
        )
        lines.extend(
            f"{label}: {points:+.1f}" for label, points in labels if points != 0
        )
        lines.append(f"Total: {self.total:.1f}")
        return lines


@dataclass(frozen=True)
class Recommendation:
    item: FurnitureItem
    breakdown: ScoreBreakdown
    reason: str

    @property
    def score(self) -> float:
        """The ranking score; always the breakdown's total."""
        return self.breakdown.total


def score_breakdown(
    item: FurnitureItem,
    *,
    preferred_style: str,
    budget: float,
    room_area_sq_ft: float,
    category_points: float = 0.0,
) -> ScoreBreakdown:
    """Score an item that has already passed the hard rules.

    ``category_points`` is the essential-category bonus for the room
    type (a bed in a bedroom, a sofa in a living room). It is a
    parameter rather than looked up here so this function stays a
    pure function of its inputs; :func:`recommend` owns the table.
    """
    if item.style == preferred_style:
        style_points = 35.0
    elif item.style == "minimalist":
        # Minimalist pieces pair reasonably well with most styles.
        style_points = 10.0
    else:
        style_points = 0.0

    # Prefer items that leave room in the budget for other pieces.
    # Rounded here so the components sum exactly to the total shown.
    budget_points = (
        round(max(0.0, 15.0 * (1.0 - item.price / budget)), 2) if budget > 0 else 0.0
    )

    # Slightly prefer a footprint that is useful without dominating.
    footprint_points = 0.0
    if room_area_sq_ft > 0:
        footprint_ratio = item.footprint_sq_ft / room_area_sq_ft
        if 0.03 <= footprint_ratio <= 0.20:
            footprint_points = 10.0
        elif footprint_ratio > 0.35:
            footprint_points = -10.0

    return ScoreBreakdown(
        base_points=50.0,
        style_points=style_points,
        budget_points=budget_points,
        footprint_points=footprint_points,
        category_points=float(category_points),
    )


def score_item(
    item: FurnitureItem,
    *,
    preferred_style: str,
    budget: float,
    room_area_sq_ft: float,
) -> float:
    """Item-only score, without the essential-category bonus."""
    return score_breakdown(
        item,
        preferred_style=preferred_style,
        budget=budget,
        room_area_sq_ft=room_area_sq_ft,
    ).total


def _reason(item: FurnitureItem, preferred_style: str, room_type: str) -> str:
    room_label = room_type.replace("_", " ")
    if item.style == preferred_style:
        style_reason = f"matches your {preferred_style} style"
    else:
        style_reason = f"adds a {item.style} accent"
    return (
        f"Fits the room with walking clearance, {style_reason}, "
        f"and is sized for a {room_label}."
    )


def recommend(
    catalog: list[FurnitureItem],
    *,
    room_type: str,
    room_length_ft: float,
    room_width_ft: float,
    budget: float,
    preferred_style: str,
    limit: int = 6,
    clearance_ft: float = DEFAULT_CLEARANCE_FT,
) -> list[Recommendation]:
    """Return up to ``limit`` diverse recommendations within total budget.

    Selection covers the room's essential categories first (see
    :data:`ESSENTIAL_CATEGORY_GROUPS`), choosing each essential pick
    so later essentials stay affordable, then fills remaining slots
    by score with at most one item per category group.

    Inputs are validated and normalized through :class:`RoomInputs`, so
    an unknown style or a non-positive budget raises ``ValueError``
    instead of silently returning no recommendations. ``clearance_ft``
    is the walking space the fit rules reserve (the app passes
    ``Settings.fit_clearance_ft``); an invalid value raises
    ``ValueError`` from the fit rules.
    """
    # Fail fast on a bad clearance even if the catalog is empty.
    clearance_ft = validate_clearance(clearance_ft)
    inputs = RoomInputs(
        room_type=room_type,
        room_length_ft=room_length_ft,
        room_width_ft=room_width_ft,
        budget=budget,
        preferred_style=preferred_style,
    )
    room_type = inputs.room_type
    room_length_ft = inputs.room_length_ft
    room_width_ft = inputs.room_width_ft
    budget = inputs.budget
    preferred_style = inputs.preferred_style
    room_area = inputs.area_sq_ft
    candidates = [
        item
        for item in catalog
        if passes_hard_rules(
            item,
            room_type=room_type,
            room_length_ft=room_length_ft,
            room_width_ft=room_width_ft,
            budget=budget,
            clearance_ft=clearance_ft,
        )
    ]
    category_points = CATEGORY_POINTS.get(room_type, {})

    # Score each candidate once; the breakdown total is the sort key,
    # so the explanation attached to a recommendation is by
    # construction the number that ranked it.
    scored = [
        (
            item,
            score_breakdown(
                item,
                preferred_style=preferred_style,
                budget=budget,
                room_area_sq_ft=room_area,
                category_points=category_points.get(item.category, 0),
            ),
        )
        for item in candidates
    ]
    ranked = sorted(scored, key=lambda pair: pair[1].total, reverse=True)

    selected: list[Recommendation] = []
    used_groups: set[str] = set()
    total = 0.0

    def category_group(category: str) -> str:
        # A sofa and a loveseat fill the same primary-seating slot;
        # every other category is its own group.
        return "primary_seating" if category in {"sofa", "loveseat"} else category

    def pick(item: FurnitureItem, breakdown: ScoreBreakdown) -> None:
        nonlocal total
        selected.append(
            Recommendation(
                item=item,
                breakdown=breakdown,
                reason=_reason(item, preferred_style, room_type),
            )
        )
        used_groups.add(category_group(item.category))
        total += item.price

    # Phase 1: cover the essential categories first, in priority
    # order. Pure score order is not enough here: a top-scored,
    # expensive sofa can eat the budget so no coffee table or TV
    # stand fits, even though a slightly cheaper sofa would have
    # covered the whole room. So each essential pick is chosen by
    # (how many later essential groups stay affordable after it,
    # then score). When the budget cannot cover every essential
    # anyway, the earlier groups still win -- a bedroom gets its
    # bed before a nightstand -- instead of reserving money for a
    # set that can never be completed.
    essential_groups = ESSENTIAL_CATEGORY_GROUPS.get(room_type, ())
    cheapest_in_group: list[float | None] = []
    for group in essential_groups:
        prices = [item.price for item, _ in ranked if item.category in group]
        cheapest_in_group.append(min(prices) if prices else None)

    for index, group in enumerate(essential_groups):
        if len(selected) >= limit:
            break
        # Only later groups that could still be picked count toward
        # coverage; with a small limit there is nothing to reserve for.
        later = cheapest_in_group[index + 1 : index + 1 + (limit - len(selected) - 1)]

        def coverable_after(price: float) -> int:
            leftover = budget - total - price
            covered = 0
            for cheapest in later:
                if cheapest is not None and cheapest <= leftover:
                    leftover -= cheapest
                    covered += 1
            return covered

        affordable = [
            (item, breakdown)
            for item, breakdown in ranked
            if item.category in group and total + item.price <= budget
        ]
        if not affordable:
            continue
        item, breakdown = max(
            affordable,
            key=lambda pair: (coverable_after(pair[0].price), pair[1].total),
        )
        pick(item, breakdown)

    # Phase 2: fill the remaining slots by score, one item per
    # category group, so the result is a room plan rather than six
    # similar chairs. Essentials already picked are skipped through
    # used_groups, and the total never exceeds the budget.
    for item, breakdown in ranked:
        if len(selected) >= limit:
            break
        if category_group(item.category) in used_groups:
            continue
        if total + item.price > budget:
            continue
        pick(item, breakdown)

    # Present in score order, so the displayed breakdown totals
    # explain the order even though essentials were selected first.
    selected.sort(key=lambda rec: rec.score, reverse=True)
    return selected
