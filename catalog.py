"""Validated loading of the furniture catalog CSV.

The catalog is hand-maintained data, so it will eventually contain a
typo: a duplicated ``item_id``, a price typed as ``$499``, a style the
ranking code has never heard of. Before this module, ``load_catalog``
trusted every row, so a bad row either crashed with a bare
``ValueError``/``KeyError`` that named no row, or -- worse -- loaded
fine and silently never matched a room (an unknown style or room type
just never gets recommended, and nobody notices).

Loading now validates the whole file against an explicit schema and
fails fast at startup with a :class:`CatalogError` listing every
problem found, each tagged with its CSV line number, so whoever edits
the catalog can fix all of them in one pass instead of one crash per
mistake. A catalog that loads is therefore one the rest of the system
can trust: unique ids, positive finite dimensions and prices, and
style/room/category values drawn from the known sets.
"""

from __future__ import annotations

import csv
import math
from pathlib import Path

from fit_rules import FurnitureItem
from models import ROOM_TYPES, STYLES

REQUIRED_COLUMNS = (
    "item_id",
    "name",
    "category",
    "width_ft",
    "depth_ft",
    "price",
    "style",
    "room_type",
)

# Categories the recommender knows how to prioritize. A new category is
# a deliberate product decision (it needs a priority in recommend.py),
# so an unrecognized value here is treated as a data error, not loaded
# and silently deprioritized.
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

# Catalog rows may suit either room; user inputs may not (see models.py).
CATALOG_ROOM_TYPES = ROOM_TYPES + ("both",)


class CatalogError(ValueError):
    """The catalog file does not match the expected schema.

    ``problems`` holds one human-readable entry per issue found, so
    callers can show them all; the exception message joins them.
    """

    def __init__(self, problems: list[str]) -> None:
        self.problems = list(problems)
        super().__init__(
            "invalid catalog:\n" + "\n".join(f"- {p}" for p in self.problems)
        )


def _normalize(value: str) -> str:
    return "_".join(value.strip().lower().replace("-", " ").split())


def _positive_number(
    raw: str, field: str, line: int, problems: list[str]
) -> float | None:
    try:
        number = float(raw)
    except ValueError:
        problems.append(f"line {line}: {field} must be a number, got {raw!r}")
        return None
    if not math.isfinite(number):
        problems.append(f"line {line}: {field} must be finite, got {raw!r}")
        return None
    if number <= 0:
        problems.append(f"line {line}: {field} must be positive, got {raw!r}")
        return None
    return number


def _check_header(fieldnames: list[str] | None, problems: list[str]) -> bool:
    """Validate the header row; return False if rows cannot be read."""
    if not fieldnames:
        problems.append("catalog is empty: no header row")
        return False
    seen: set[str] = set()
    for column in fieldnames:
        if column in seen:
            problems.append(f"duplicate column in header: {column!r}")
        seen.add(column)
    missing = [c for c in REQUIRED_COLUMNS if c not in seen]
    if missing:
        problems.append(f"missing required column(s): {', '.join(missing)}")
    extra = [c for c in fieldnames if c not in REQUIRED_COLUMNS]
    if extra:
        problems.append(f"unexpected column(s): {', '.join(extra)}")
    # Extra columns are reported but rows are still readable; missing or
    # duplicated columns make row values ambiguous, so stop there.
    return not missing and len(seen) == len(fieldnames)


def load_catalog(path: str | Path) -> list[FurnitureItem]:
    """Load and validate the furniture catalog from CSV.

    Raises :class:`CatalogError` listing every schema problem found
    (with line numbers) rather than returning a partial catalog.
    """
    problems: list[str] = []
    items: list[FurnitureItem] = []
    first_seen_line: dict[str, int] = {}

    with Path(path).open(newline="", encoding="utf-8") as file:
        reader = csv.DictReader(file)
        if not _check_header(reader.fieldnames, problems):
            raise CatalogError(problems)

        # Line 1 is the header, so data rows start at line 2.
        for line, row in enumerate(reader, start=2):
            if None in row:
                problems.append(
                    f"line {line}: row has more fields than the header"
                )
                continue
            if any(row[column] is None for column in REQUIRED_COLUMNS):
                problems.append(
                    f"line {line}: row has fewer fields than the header"
                )
                continue
            if not any(row[column].strip() for column in REQUIRED_COLUMNS):
                continue  # tolerate blank lines between data rows

            row_problems_before = len(problems)

            item_id = row["item_id"].strip()
            name = row["name"].strip()
            category = _normalize(row["category"])
            style = _normalize(row["style"])
            room_type = _normalize(row["room_type"])

            if not item_id:
                problems.append(f"line {line}: item_id is empty")
            elif item_id in first_seen_line:
                problems.append(
                    f"line {line}: duplicate item_id {item_id!r} "
                    f"(first seen on line {first_seen_line[item_id]})"
                )
            else:
                first_seen_line[item_id] = line
            if not name:
                problems.append(f"line {line}: name is empty")
            if category not in CATEGORIES:
                problems.append(
                    f"line {line}: category must be one of "
                    f"{', '.join(CATEGORIES)}, got {row['category']!r}"
                )
            if style not in STYLES:
                problems.append(
                    f"line {line}: style must be one of "
                    f"{', '.join(STYLES)}, got {row['style']!r}"
                )
            if room_type not in CATALOG_ROOM_TYPES:
                problems.append(
                    f"line {line}: room_type must be one of "
                    f"{', '.join(CATALOG_ROOM_TYPES)}, got {row['room_type']!r}"
                )

            width_ft = _positive_number(row["width_ft"], "width_ft", line, problems)
            depth_ft = _positive_number(row["depth_ft"], "depth_ft", line, problems)
            price = _positive_number(row["price"], "price", line, problems)

            if len(problems) > row_problems_before:
                continue  # bad row: reported above, never loaded
            items.append(
                FurnitureItem(
                    item_id=item_id,
                    name=name,
                    category=category,
                    width_ft=width_ft,
                    depth_ft=depth_ft,
                    price=price,
                    style=style,
                    room_type=room_type,
                )
            )

    if not items and not problems:
        problems.append("catalog contains no items")
    if problems:
        raise CatalogError(problems)
    return items
