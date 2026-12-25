"""Deterministic size and budget checks.

These rules are intentionally separate from any AI model: a model may
suggest furniture, but code decides whether an item can physically fit
in the room and whether it is inside the user's budget.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class FurnitureItem:
    item_id: str
    name: str
    category: str
    width_ft: float
    depth_ft: float
    price: float
    style: str
    room_type: str  # "bedroom", "living_room", or "both"

    @property
    def footprint_sq_ft(self) -> float:
        return self.width_ft * self.depth_ft


def fits_room(
    item: FurnitureItem,
    room_length_ft: float,
    room_width_ft: float,
    clearance_ft: float = 0.5,
) -> bool:
    """Return True if the item fits, allowing a 90-degree rotation.

    ``clearance_ft`` is reserved walking space, so an item that exactly
    spans the room is rejected rather than treated as a good fit.
    """
    if room_length_ft <= 0 or room_width_ft <= 0:
        return False

    usable_length = room_length_ft - clearance_ft
    usable_width = room_width_ft - clearance_ft
    if usable_length <= 0 or usable_width <= 0:
        return False

    fits_normally = item.width_ft <= usable_length and item.depth_ft <= usable_width
    fits_rotated = item.depth_ft <= usable_length and item.width_ft <= usable_width
    return fits_normally or fits_rotated


def within_budget(item: FurnitureItem, budget: float) -> bool:
    """Return True if this single item does not exceed the total budget."""
    return budget > 0 and item.price <= budget


def passes_hard_rules(
    item: FurnitureItem,
    *,
    room_type: str,
    room_length_ft: float,
    room_width_ft: float,
    budget: float,
) -> bool:
    """Apply every non-negotiable rule before ranking an item."""
    if item.room_type not in {room_type, "both"}:
        return False
    return fits_room(item, room_length_ft, room_width_ft) and within_budget(item, budget)
