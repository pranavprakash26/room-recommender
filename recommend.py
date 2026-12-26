"""Catalog loading and the version-1 rule-based recommender.

Version 1 ranks catalog items with transparent scoring. The feedback
collected by the app can later train a ranking model, which should only
replace this baseline if it beats it on held-out rooms.
"""

import csv
from dataclasses import dataclass
from pathlib import Path

from fit_rules import FurnitureItem, passes_hard_rules
from models import RoomInputs


@dataclass(frozen=True)
class Recommendation:
    item: FurnitureItem
    score: float
    reason: str


def load_catalog(path: str | Path) -> list[FurnitureItem]:
    """Load the furniture catalog from CSV."""
    items: list[FurnitureItem] = []
    with Path(path).open(newline="", encoding="utf-8") as file:
        for row in csv.DictReader(file):
            items.append(
                FurnitureItem(
                    item_id=row["item_id"],
                    name=row["name"],
                    category=row["category"],
                    width_ft=float(row["width_ft"]),
                    depth_ft=float(row["depth_ft"]),
                    price=float(row["price"]),
                    style=row["style"],
                    room_type=row["room_type"],
                )
            )
    return items


def score_item(
    item: FurnitureItem,
    *,
    preferred_style: str,
    budget: float,
    room_area_sq_ft: float,
) -> float:
    """Score an item that has already passed the hard rules."""
    score = 50.0

    if item.style == preferred_style:
        score += 35.0
    elif item.style == "minimalist":
        # Minimalist pieces pair reasonably well with most styles.
        score += 10.0

    # Prefer items that leave room in the budget for other pieces.
    if budget > 0:
        score += max(0.0, 15.0 * (1.0 - item.price / budget))

    # Slightly prefer a footprint that is useful without dominating.
    if room_area_sq_ft > 0:
        footprint_ratio = item.footprint_sq_ft / room_area_sq_ft
        if 0.03 <= footprint_ratio <= 0.20:
            score += 10.0
        elif footprint_ratio > 0.35:
            score -= 10.0

    return round(score, 2)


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
) -> list[Recommendation]:
    """Return up to ``limit`` diverse recommendations within total budget.

    Inputs are validated and normalized through :class:`RoomInputs`, so
    an unknown style or a non-positive budget raises ``ValueError``
    instead of silently returning no recommendations.
    """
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
        )
    ]
    # Essential furniture for the room should be considered before
    # optional extras, even when an extra is cheaper.
    category_priority = {
        "bedroom": {
            "bed": 60,
            "nightstand": 40,
            "dresser": 36,
            "rug": 24,
            "desk": 00,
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
    }.get(room_type, {})

    ranked = sorted(
        candidates,
        key=lambda item: score_item(
            item,
            preferred_style=preferred_style,
            budget=budget,
            room_area_sq_ft=room_area,
        )
        + category_priority.get(item.category, 0),
        reverse=True,
    )

    selected: list[Recommendation] = []
    used_categories: set[str] = set()
    total = 0.0

    # First pass: one item per category, so the result is a room plan
    # rather than six similar chairs. A sofa and a loveseat also count
    # as the same primary-seating slot.
    def category_group(category: str) -> str:
        return "primary_seating" if category in {"sofa", "loveseat"} else category

    for item in ranked:
        if len(selected) >= limit:
            break
        if category_group(item.category) in used_categories or total + item.price > budget:
            continue
        selected.append(
            Recommendation(
                item=item,
                score=score_item(
                    item,
                    preferred_style=preferred_style,
                    budget=budget,
                    room_area_sq_ft=room_area,
                ),
                reason=_reason(item, preferred_style, room_type),
            )
        )
        used_categories.add(category_group(item.category))
        total += item.price

    return selected
