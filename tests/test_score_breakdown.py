import unittest
from pathlib import Path

from fit_rules import FurnitureItem
from recommend import load_catalog, recommend, score_breakdown, score_item

CATALOG = Path(__file__).parents[1] / "data" / "catalog.csv"


def make_item(**overrides):
    fields = {
        "item_id": "test-1",
        "name": "Test Sofa",
        "category": "sofa",
        "width_ft": 6.0,
        "depth_ft": 3.0,
        "price": 500.0,
        "style": "modern",
        "room_type": "living_room",
    }
    fields.update(overrides)
    return FurnitureItem(**fields)


class ScoreBreakdownTest(unittest.TestCase):
    def test_components_sum_to_total(self):
        breakdown = score_breakdown(
            make_item(),
            preferred_style="modern",
            budget=1800,
            room_area_sq_ft=154,
            category_points=60,
        )
        self.assertEqual(breakdown.base_points, 50.0)
        self.assertEqual(breakdown.style_points, 35.0)
        self.assertEqual(breakdown.footprint_points, 10.0)
        self.assertEqual(breakdown.category_points, 60.0)
        component_sum = (
            breakdown.base_points
            + breakdown.style_points
            + breakdown.budget_points
            + breakdown.footprint_points
            + breakdown.category_points
        )
        self.assertAlmostEqual(component_sum, breakdown.total, places=2)

    def test_style_points_for_match_minimalist_and_mismatch(self):
        kwargs = {"budget": 1000, "room_area_sq_ft": 120}
        match = score_breakdown(make_item(), preferred_style="modern", **kwargs)
        minimalist = score_breakdown(
            make_item(style="minimalist"), preferred_style="modern", **kwargs
        )
        mismatch = score_breakdown(
            make_item(style="rustic"), preferred_style="modern", **kwargs
        )
        self.assertEqual(match.style_points, 35.0)
        self.assertEqual(minimalist.style_points, 10.0)
        self.assertEqual(mismatch.style_points, 0.0)

    def test_cheaper_item_earns_more_budget_points(self):
        kwargs = {"preferred_style": "modern", "budget": 1000, "room_area_sq_ft": 120}
        cheap = score_breakdown(make_item(price=100.0), **kwargs)
        pricey = score_breakdown(make_item(price=900.0), **kwargs)
        self.assertGreater(cheap.budget_points, pricey.budget_points)
        # An item at the full budget leaves no headroom.
        full = score_breakdown(make_item(price=1000.0), **kwargs)
        self.assertEqual(full.budget_points, 0.0)

    def test_oversized_footprint_is_penalized(self):
        # 18 sq ft in a 40 sq ft room is 45% of the floor.
        breakdown = score_breakdown(
            make_item(),
            preferred_style="modern",
            budget=1000,
            room_area_sq_ft=40,
        )
        self.assertEqual(breakdown.footprint_points, -10.0)

    def test_score_item_excludes_category_bonus(self):
        item = make_item()
        kwargs = {"preferred_style": "modern", "budget": 1000, "room_area_sq_ft": 120}
        self.assertEqual(score_item(item, **kwargs), score_breakdown(item, **kwargs).total)
        with_category = score_breakdown(item, category_points=60, **kwargs)
        self.assertEqual(with_category.total, score_item(item, **kwargs) + 60)

    def test_as_dict_and_explain_cover_every_component(self):
        breakdown = score_breakdown(
            make_item(),
            preferred_style="modern",
            budget=1800,
            room_area_sq_ft=154,
            category_points=60,
        )
        as_dict = breakdown.as_dict()
        self.assertEqual(
            set(as_dict), {"base", "style", "budget", "footprint", "category", "total"}
        )
        self.assertEqual(as_dict["total"], breakdown.total)
        explanation = "\n".join(breakdown.explain())
        for label in ("Base", "Style", "Budget", "Footprint", "Essential", "Total"):
            self.assertIn(label, explanation)

    def test_explain_omits_zero_components(self):
        breakdown = score_breakdown(
            make_item(style="rustic", price=1000.0),
            preferred_style="modern",
            budget=1000,
            room_area_sq_ft=120,
        )
        explanation = "\n".join(breakdown.explain())
        self.assertNotIn("Style match", explanation)
        self.assertNotIn("Essential category", explanation)


class RecommendationBreakdownTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = load_catalog(CATALOG)

    def test_every_recommendation_explains_its_score(self):
        recommendations = recommend(
            self.catalog,
            room_type="living_room",
            room_length_ft=14,
            room_width_ft=11,
            budget=1800,
            preferred_style="modern",
        )
        self.assertTrue(recommendations)
        for rec in recommendations:
            self.assertEqual(rec.score, rec.breakdown.total)
            self.assertTrue(rec.breakdown.explain())
            self.assertEqual(rec.breakdown.as_dict()["total"], rec.score)

    def test_recommendations_are_in_breakdown_total_order(self):
        # The displayed score must explain the order: no later pick may
        # outscore an earlier one (category diversity can only skip
        # items, never promote a lower-scored one above a higher one
        # that was also picked).
        recommendations = recommend(
            self.catalog,
            room_type="bedroom",
            room_length_ft=12,
            room_width_ft=10,
            budget=1800,
            preferred_style="scandinavian",
        )
        scores = [rec.score for rec in recommendations]
        self.assertEqual(scores, sorted(scores, reverse=True))

    def test_essential_category_bonus_is_visible(self):
        recommendations = recommend(
            self.catalog,
            room_type="living_room",
            room_length_ft=14,
            room_width_ft=11,
            budget=1800,
            preferred_style="modern",
        )
        seating = [
            rec
            for rec in recommendations
            if rec.item.category in {"sofa", "loveseat"}
        ]
        self.assertTrue(seating)
        self.assertGreater(seating[0].breakdown.category_points, 0)


if __name__ == "__main__":
    unittest.main()
