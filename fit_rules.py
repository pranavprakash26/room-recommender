"""Deterministic size and budget checks.

These rules are intentionally separate from any AI model: a model may
suggest furniture, but code decides whether an item can physically fit
in the room and whether it is inside the user's budget.
"""

import math
from dataclasses import dataclass

# Walking space reserved by default, in feet. Deployments can override
# it through config.Settings (FIT_CLEARANCE_FT); this constant is the
# fallback for direct callers of the rules below.
DEFAULT_CLEARANCE_FT = 0.5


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


def validate_clearance(clearance_ft: float) -> float:
    """Reject clearance values that would silently corrupt the check.

    A negative clearance would make the usable room *bigger* than the
    real room, and NaN would make every comparison False; both are
    configuration errors, so they raise instead of returning a
    misleading fit/no-fit answer. Zero is allowed: it means the item
    may span the room exactly.
    """
    if isinstance(clearance_ft, bool) or not isinstance(clearance_ft, (int, float)):
        raise ValueError(
            f"clearance_ft must be a number, got {type(clearance_ft).__name__}"
        )
    clearance = float(clearance_ft)
    if not math.isfinite(clearance):
        raise ValueError(f"clearance_ft must be finite, got {clearance_ft!r}")
    if clearance < 0:
        raise ValueError(f"clearance_ft must not be negative, got {clearance_ft!r}")
    return clearance


def fits_room(
    item: FurnitureItem,
    room_length_ft: float,
    room_width_ft: float,
    clearance_ft: float = DEFAULT_CLEARANCE_FT,
) -> bool:
    """Return True if the item fits, allowing a 90-degree rotation.

    ``clearance_ft`` is reserved walking space subtracted from each
    room dimension, so with the default 0.5 ft an item that exactly
    spans the room is rejected rather than treated as a good fit.
    An item exactly as large as the usable (post-clearance) space
    does fit. Invalid clearance values raise ``ValueError`` (see
    :func:`validate_clearance`); non-positive room or item
    dimensions simply never fit.
    """
    clearance_ft = validate_clearance(clearance_ft)
    if room_length_ft <= 0 or room_width_ft <= 0:
        return False
    if item.width_ft <= 0 or item.depth_ft <= 0:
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
    clearance_ft: float = DEFAULT_CLEARANCE_FT,
) -> bool:
    """Apply every non-negotiable rule before ranking an item."""
    # Validate eagerly so a bad clearance fails fast even for items
    # that would be rejected on room type alone.
    clearance_ft = validate_clearance(clearance_ft)
    if item.room_type not in {room_type, "both"}:
        return False
    return fits_room(
        item, room_length_ft, room_width_ft, clearance_ft=clearance_ft
    ) and within_budget(item, budget)
