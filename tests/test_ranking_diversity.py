import unittest
from pathlib import Path

from fit_rules import FurnitureItem
from recommend import load_catalog, recommend

CATALOG = Path(__file__).parents[1] / "data" / "catalog.csv"


def make_item(item_id, category, price, style="modern", room_type="living_room"):
    return FurnitureItem(
        item_id=item_id,
        name=item_id,
        category=category,
        width_ft=3.0,
        depth_ft=2.0,
        price=float(price),
        style=style,
        room_type=room_type,
    )


def living_room(catalog, budget=1000, limit=6):
    return recommend(
        catalog,
        room_type="living_room",
        room_length_ft=14,
        room_width_ft=11,
        budget=budget,
        preferred_style="modern",
        limit=limit,
    )


class EssentialCoverageTest(unittest.TestCase):
    def test_cheaper_sofa_wins_when_it_keeps_essentials_affordable(self):
        # The modern sofa outscores the traditional one, but at $900
        # it leaves no room for both a coffee table and a TV stand
        # on a $1,000 budget. Coverage beats the style points.
        catalog = [
            make_item("sofa-modern", "sofa", 900),
            make_item("sofa-traditional", "sofa", 600, style="traditional"),
            make_item("coffee", "coffee_table", 150),
            make_item("tv", "tv_stand", 150),
        ]
        recs = living_room(catalog)
        self.assertEqual(
            {rec.item.category for rec in recs},
            {"sofa", "coffee_table", "tv_stand"},
        )
        self.assertIn("sofa-traditional", {rec.item.item_id for rec in recs})
        self.assertLessEqual(sum(rec.item.price for rec in recs), 1000)

    def test_top_sofa_wins_when_essentials_fit_either_way(self):
        catalog = [
            make_item("sofa-modern", "sofa", 900),
            make_item("sofa-traditional", "sofa", 600, style="traditional"),
            make_item("coffee", "coffee_table", 150),
            make_item("tv", "tv_stand", 150),
        ]
        recs = living_room(catalog, budget=2000)
        self.assertIn("sofa-modern", {rec.item.item_id for rec in recs})

    def test_bedroom_essentials_covered_before_extras(self):
        catalog = [
            make_item("bed-pricey", "bed", 850, room_type="bedroom"),
            make_item(
                "bed-plain", "bed", 500, style="traditional", room_type="bedroom"
            ),
            make_item("nightstand", "nightstand", 120, room_type="bedroom"),
            make_item("dresser", "dresser", 250, room_type="bedroom"),
            make_item("rug", "rug", 80, room_type="both"),
        ]
        recs = recommend(
            catalog,
            room_type="bedroom",
            room_length_ft=12,
            room_width_ft=10,
            budget=1000,
            preferred_style="modern",
        )
        categories = {rec.item.category for rec in recs}
        self.assertTrue({"bed", "nightstand", "dresser"} <= categories)
        self.assertIn("bed-plain", {rec.item.item_id for rec in recs})

    def test_primary_essential_still_picked_when_rest_unaffordable(self):
        # No bed leaves room for a nightstand and dresser here; the
        # bed must still be picked rather than reserving the whole
        # budget for a set that can never be completed.
        catalog = [
            make_item("bed", "bed", 500, room_type="bedroom"),
            make_item("nightstand", "nightstand", 400, room_type="bedroom"),
            make_item("dresser", "dresser", 400, room_type="bedroom"),
        ]
        recs = recommend(
            catalog,
            room_type="bedroom",
            room_length_ft=12,
            room_width_ft=10,
            budget=600,
            preferred_style="modern",
        )
        self.assertEqual([rec.item.category for rec in recs], ["bed"])

    def test_small_limit_prioritizes_essentials_over_extras(self):
        # The rug outscores the coffee table (style match beats the
        # category gap), but with only two slots the coffee table,
        # an essential, is picked before the rug.
        catalog = [
            make_item("sofa", "sofa", 500),
            make_item("coffee", "coffee_table", 150, style="traditional"),
            make_item("rug", "rug", 80, room_type="both"),
        ]
        recs = living_room(catalog, limit=2)
        self.assertEqual(
            {rec.item.category for rec in recs}, {"sofa", "coffee_table"}
        )


class DiversityTest(unittest.TestCase):
    def test_one_item_per_category_and_primary_seating_slot(self):
        catalog = [
            make_item("sofa-a", "sofa", 500),
            make_item("sofa-b", "sofa", 450),
            make_item("loveseat", "loveseat", 400),
            make_item("armchair-a", "armchair", 200),
            make_item("armchair-b", "armchair", 180),
            make_item("coffee", "coffee_table", 150),
            make_item("tv", "tv_stand", 150),
            make_item("rug", "rug", 80, room_type="both"),
            make_item("lamp", "floor_lamp", 60, room_type="both"),
        ]
        recs = living_room(catalog, budget=3000)
        categories = [rec.item.category for rec in recs]
        self.assertEqual(len(categories), len(set(categories)))
        self.assertFalse({"sofa", "loveseat"} <= set(categories))
        self.assertEqual(categories.count("armchair"), 1)

    def test_real_catalog_covers_essentials_within_budget(self):
        catalog = load_catalog(CATALOG)
        for room_type, essentials in (
            ("living_room", {"coffee_table", "tv_stand"}),
            ("bedroom", {"bed", "nightstand", "dresser"}),
        ):
            recs = recommend(
                catalog,
                room_type=room_type,
                room_length_ft=14,
                room_width_ft=11,
                budget=1800,
                preferred_style="modern",
            )
            categories = {rec.item.category for rec in recs}
            self.assertTrue(
                essentials <= categories, f"{room_type}: {categories}"
            )
            if room_type == "living_room":
                self.assertTrue(categories & {"sofa", "loveseat"})
            self.assertLessEqual(sum(rec.item.price for rec in recs), 1800)
            scores = [rec.score for rec in recs]
            self.assertEqual(scores, sorted(scores, reverse=True))


if __name__ == "__main__":
    unittest.main()
