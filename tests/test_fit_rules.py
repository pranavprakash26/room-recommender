import math
import unittest

from config import Settings, load_settings
from fit_rules import (
    DEFAULT_CLEARANCE_FT,
    FurnitureItem,
    fits_room,
    passes_hard_rules,
    validate_clearance,
    within_budget,
)
from recommend import recommend


def make_item(**overrides):
    values = {
        "item_id": "item-1",
        "name": "Test Sofa",
        "category": "sofa",
        "width_ft": 6.0,
        "depth_ft": 3.0,
        "price": 500.0,
        "style": "modern",
        "room_type": "living_room",
    }
    values.update(overrides)
    return FurnitureItem(**values)


class FitRulesTest(unittest.TestCase):
    def test_item_fits_with_clearance(self):
        self.assertTrue(fits_room(make_item(), room_length_ft=12, room_width_ft=10))

    def test_item_can_rotate_to_fit(self):
        item = make_item(width_ft=9.0, depth_ft=3.0)
        self.assertTrue(fits_room(item, room_length_ft=7, room_width_ft=10))

    def test_oversized_item_is_rejected(self):
        item = make_item(width_ft=13.0, depth_ft=4.0)
        self.assertFalse(fits_room(item, room_length_ft=12, room_width_ft=10))

    def test_budget_rule(self):
        self.assertTrue(within_budget(make_item(price=500), budget=500))
        self.assertFalse(within_budget(make_item(price=501), budget=500))

    def test_wrong_room_type_is_rejected(self):
        self.assertFalse(
            passes_hard_rules(
                make_item(),
                room_type="bedroom",
                room_length_ft=12,
                room_width_ft=10,
                budget=1000,
            )
        )


class ClearanceEdgeCasesTest(unittest.TestCase):
    """Rotation and tight-room boundaries around the clearance rule."""

    def test_item_exactly_filling_usable_space_fits(self):
        # 10 ft room - 0.5 ft clearance = 9.5 ft usable; exactly that fits.
        item = make_item(width_ft=9.5, depth_ft=9.5)
        self.assertTrue(fits_room(item, room_length_ft=10, room_width_ft=10))

    def test_item_just_over_usable_space_fails_in_both_orientations(self):
        item = make_item(width_ft=9.6, depth_ft=3.0)
        self.assertFalse(fits_room(item, room_length_ft=10, room_width_ft=10))
        # Rotating the room does not help either: 9.6 > 10 - 0.5 both ways.
        self.assertFalse(fits_room(item, room_length_ft=10, room_width_ft=4))

    def test_zero_clearance_allows_item_spanning_the_room_exactly(self):
        item = make_item(width_ft=10.0, depth_ft=4.0)
        self.assertFalse(fits_room(item, room_length_ft=10, room_width_ft=10))
        self.assertTrue(
            fits_room(item, room_length_ft=10, room_width_ft=10, clearance_ft=0)
        )

    def test_larger_clearance_rejects_a_previously_fitting_item(self):
        item = make_item(width_ft=8.0, depth_ft=3.0)
        self.assertTrue(fits_room(item, room_length_ft=10, room_width_ft=10))
        self.assertFalse(
            fits_room(item, room_length_ft=10, room_width_ft=10, clearance_ft=2.5)
        )

    def test_rotation_only_fit_is_lost_when_clearance_grows(self):
        # 9x3 item in a 7x10 room fits only rotated (9 <= 10 - 0.5).
        item = make_item(width_ft=9.0, depth_ft=3.0)
        self.assertTrue(fits_room(item, room_length_ft=7, room_width_ft=10))
        self.assertFalse(
            fits_room(item, room_length_ft=7, room_width_ft=10, clearance_ft=1.5)
        )

    def test_clearance_consuming_a_dimension_leaves_no_fit(self):
        tiny = make_item(width_ft=0.5, depth_ft=0.5)
        self.assertFalse(
            fits_room(tiny, room_length_ft=10, room_width_ft=2, clearance_ft=2)
        )
        self.assertFalse(
            fits_room(tiny, room_length_ft=10, room_width_ft=2, clearance_ft=5)
        )

    def test_non_positive_room_or_item_dimensions_never_fit(self):
        self.assertFalse(fits_room(make_item(), room_length_ft=0, room_width_ft=10))
        self.assertFalse(fits_room(make_item(), room_length_ft=10, room_width_ft=-1))
        self.assertFalse(
            fits_room(
                make_item(width_ft=0), room_length_ft=10, room_width_ft=10,
                clearance_ft=0,
            )
        )

    def test_invalid_clearance_raises_instead_of_guessing(self):
        for bad in (-0.5, math.nan, math.inf, -math.inf, True, "0.5", None):
            with self.subTest(clearance_ft=bad):
                with self.assertRaises(ValueError):
                    validate_clearance(bad)
                with self.assertRaises(ValueError):
                    fits_room(
                        make_item(), room_length_ft=10, room_width_ft=10,
                        clearance_ft=bad,
                    )

    def test_passes_hard_rules_forwards_clearance_and_validates_eagerly(self):
        item = make_item(width_ft=9.6, depth_ft=3.0)
        rules = dict(
            room_type="living_room", room_length_ft=10, room_width_ft=10,
            budget=1000,
        )
        self.assertFalse(passes_hard_rules(item, **rules))
        self.assertTrue(passes_hard_rules(item, clearance_ft=0, **rules))
        # Bad clearance raises even when the room type already rejects.
        with self.assertRaises(ValueError):
            passes_hard_rules(
                item, **{**rules, "room_type": "bedroom"}, clearance_ft=-1
            )


class ConfigurableClearanceTest(unittest.TestCase):
    """FIT_CLEARANCE_FT flows from settings into recommendations."""

    def test_default_setting_matches_fit_rules_default(self):
        self.assertEqual(Settings().fit_clearance_ft, DEFAULT_CLEARANCE_FT)
        self.assertEqual(load_settings({}).fit_clearance_ft, DEFAULT_CLEARANCE_FT)

    def test_env_override_is_parsed(self):
        settings = load_settings({"FIT_CLEARANCE_FT": "1.25"})
        self.assertEqual(settings.fit_clearance_ft, 1.25)
        self.assertEqual(load_settings({"FIT_CLEARANCE_FT": "0"}).fit_clearance_ft, 0)

    def test_invalid_env_values_are_rejected(self):
        for env in (
            {"FIT_CLEARANCE_FT": "-1"},
            {"FIT_CLEARANCE_FT": "nan"},
            {"FIT_CLEARANCE_FT": "inf"},
            {"FIT_CLEARANCE_FT": "6"},  # >= default MIN_ROOM_FT: no usable space
            {"FIT_CLEARANCE_FT": "roomy"},
        ):
            with self.subTest(env=env), self.assertRaises(ValueError):
                load_settings(env)

    def test_recommend_respects_custom_clearance(self):
        catalog = [make_item(width_ft=9.6, depth_ft=3.0, price=400)]
        room = dict(
            room_type="living_room", room_length_ft=10, room_width_ft=10,
            budget=1000, preferred_style="modern",
        )
        self.assertEqual(recommend(catalog, **room), [])
        self.assertEqual(len(recommend(catalog, clearance_ft=0, **room)), 1)
        with self.assertRaises(ValueError):
            recommend([], clearance_ft=-1, **room)


if __name__ == "__main__":
    unittest.main()
