import math
import unittest
from dataclasses import FrozenInstanceError
from pathlib import Path

from config import Settings
from models import ROOM_TYPES, STYLES, RoomInputs
from recommend import load_catalog, recommend

CATALOG = Path(__file__).parents[1] / "data" / "catalog.csv"


def make_inputs(**overrides):
    values = {
        "room_type": "living_room",
        "room_length_ft": 14,
        "room_width_ft": 11,
        "budget": 1800,
        "preferred_style": "modern",
    }
    values.update(overrides)
    return RoomInputs(**values)


class RoomInputsTest(unittest.TestCase):
    def test_valid_inputs_are_normalized_to_catalog_values(self):
        inputs = make_inputs(
            room_type="Living Room", preferred_style=" Modern "
        )
        self.assertEqual(inputs.room_type, "living_room")
        self.assertEqual(inputs.preferred_style, "modern")
        # Ints are accepted and stored as floats.
        self.assertEqual(inputs.room_length_ft, 14.0)
        self.assertEqual(inputs.area_sq_ft, 154.0)

    def test_hyphenated_room_type_is_normalized(self):
        self.assertEqual(
            make_inputs(room_type="living-room").room_type, "living_room"
        )

    def test_every_catalog_style_and_room_type_is_accepted(self):
        for room_type in ROOM_TYPES:
            for style in STYLES:
                inputs = make_inputs(room_type=room_type, preferred_style=style)
                self.assertEqual(inputs.preferred_style, style)

    def test_unknown_room_type_and_style_name_the_field(self):
        # "both" is a catalog value, not something a user can pick.
        with self.assertRaisesRegex(ValueError, "room_type must be one of"):
            make_inputs(room_type="both")
        with self.assertRaisesRegex(ValueError, "preferred_style must be one of"):
            make_inputs(preferred_style="art-deco")
        with self.assertRaisesRegex(ValueError, "room_type must be a string"):
            make_inputs(room_type=None)

    def test_non_positive_and_non_finite_numbers_are_rejected(self):
        for field in ("room_length_ft", "room_width_ft", "budget"):
            for bad in (0, -1, math.nan, math.inf, -math.inf):
                with self.subTest(field=field, bad=bad):
                    with self.assertRaisesRegex(ValueError, field):
                        make_inputs(**{field: bad})

    def test_non_numeric_and_bool_values_are_rejected(self):
        for bad in ("14", None, True):
            with self.subTest(bad=bad):
                with self.assertRaisesRegex(ValueError, "room_length_ft"):
                    make_inputs(room_length_ft=bad)

    def test_inputs_are_immutable(self):
        with self.assertRaises(FrozenInstanceError):
            make_inputs().budget = 5

    def test_check_bounds_uses_configured_limits(self):
        settings = Settings()  # rooms 6-40 ft, budget $100-$20,000
        inputs = make_inputs()
        self.assertIs(inputs.check_bounds(settings), inputs)
        for overrides in (
            {"room_length_ft": 5},
            {"room_width_ft": 41},
            {"budget": 50},
            {"budget": 25_000},
        ):
            with self.subTest(overrides=overrides):
                with self.assertRaises(ValueError):
                    make_inputs(**overrides).check_bounds(settings)
        # Boundary values are inside the bounds.
        make_inputs(room_length_ft=6, room_width_ft=40, budget=100).check_bounds(
            settings
        )

    def test_recommend_rejects_invalid_inputs_instead_of_returning_empty(self):
        catalog = load_catalog(CATALOG)
        with self.assertRaisesRegex(ValueError, "budget"):
            recommend(
                catalog,
                room_type="bedroom",
                room_length_ft=12,
                room_width_ft=10,
                budget=-100,
                preferred_style="modern",
            )

    def test_recommend_normalizes_ui_spellings(self):
        catalog = load_catalog(CATALOG)
        recommendations = recommend(
            catalog,
            room_type="Living Room",
            room_length_ft=14,
            room_width_ft=11,
            budget=1800,
            preferred_style="Modern",
        )
        self.assertTrue(recommendations)
        for rec in recommendations:
            self.assertIn(rec.item.room_type, {"living_room", "both"})


if __name__ == "__main__":
    unittest.main()
