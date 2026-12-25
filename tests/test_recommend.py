import unittest
from pathlib import Path

from recommend import load_catalog, recommend

CATALOG = Path(__file__).parents[1] / "data" / "catalog.csv"


class RecommendTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = load_catalog(CATALOG)

    def test_catalog_has_50_to_100_items(self):
        self.assertGreaterEqual(len(self.catalog), 50)
        self.assertLessEqual(len(self.catalog), 100)

    def test_recommendations_respect_room_and_total_budget(self):
        recommendations = recommend(
            self.catalog,
            room_type="living_room",
            room_length_ft=14,
            room_width_ft=11,
            budget=1800,
            preferred_style="modern",
        )
        self.assertGreaterEqual(len(recommendations), 3)
        self.assertLessEqual(len(recommendations), 6)
        self.assertLessEqual(sum(rec.item.price for rec in recommendations), 1800)
        for rec in recommendations:
            self.assertIn(rec.item.room_type, {"living_room", "both"})

    def test_bedroom_recommendations_do_not_include_sofas(self):
        recommendations = recommend(
            self.catalog,
            room_type="bedroom",
            room_length_ft=12,
            room_width_ft=10,
            budget=1800,
            preferred_style="scandinavian",
        )
        self.assertTrue(recommendations)
        self.assertNotIn("sofa", {rec.item.category for rec in recommendations})


if __name__ == "__main__":
    unittest.main()
