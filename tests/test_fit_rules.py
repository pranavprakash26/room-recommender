import unittest

from fit_rules import FurnitureItem, fits_room, passes_hard_rules, within_budget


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


if __name__ == "__main__":
    unittest.main()
