"""Consent-based feedback logging for a future ranking model.

Photos are never stored here. Each row records structured room features,
the item that was shown, its rank, and the user's rating. Over time,
those rows become training data for learning which recommendations
people actually like.
"""

import csv
from datetime import datetime, timezone
from pathlib import Path

from fit_rules import FurnitureItem

FEEDBACK_FIELDS = [
    "timestamp_utc",
    "session_id",
    "room_type",
    "room_length_ft",
    "room_width_ft",
    "budget",
    "preferred_style",
    "item_id",
    "category",
    "item_style",
    "style_match",
    "item_width_ft",
    "item_depth_ft",
    "item_price",
    "rank",
    "rating",
]


def log_feedback(
    path: str | Path,
    *,
    consent: bool,
    session_id: str,
    room_type: str,
    room_length_ft: float,
    room_width_ft: float,
    budget: float,
    preferred_style: str,
    item: FurnitureItem,
    rank: int,
    rating: int,
) -> bool:
    """Append one rating if the user consented. Rating is 1 or -1."""
    if not consent:
        return False
    if rating not in {-1, 1}:
        raise ValueError("rating must be 1 (thumbs up) or -1 (thumbs down)")

    feedback_path = Path(path)
    feedback_path.parent.mkdir(parents=True, exist_ok=True)
    write_header = not feedback_path.exists()

    row = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "session_id": session_id,
        "room_type": room_type,
        "room_length_ft": room_length_ft,
        "room_width_ft": room_width_ft,
        "budget": budget,
        "preferred_style": preferred_style,
        "item_id": item.item_id,
        "category": item.category,
        "item_style": item.style,
        "style_match": int(item.style == preferred_style),
        "item_width_ft": item.width_ft,
        "item_depth_ft": item.depth_ft,
        "item_price": item.price,
        "rank": rank,
        "rating": rating,
    }

    with feedback_path.open("a", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=FEEDBACK_FIELDS)
        if write_header:
            writer.writeheader()
        writer.writerow(row)
    return True
