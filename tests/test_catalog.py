import tempfile
import unittest
from pathlib import Path

from catalog import CatalogError, load_catalog

HEADER = "item_id,name,category,width_ft,depth_ft,price,style,room_type"
GOOD_ROW = "item-001,Modern Sofa,sofa,6.5,3.0,899,modern,living_room"
CATALOG = Path(__file__).parents[1] / "data" / "catalog.csv"


class LoadCatalogTest(unittest.TestCase):
    def load(self, text):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "catalog.csv"
            path.write_text(text, encoding="utf-8")
            return load_catalog(path)

    def problems(self, text):
        with self.assertRaises(CatalogError) as caught:
            self.load(text)
        return caught.exception.problems

    def test_real_catalog_loads(self):
        items = load_catalog(CATALOG)
        self.assertEqual(len(items), 84)
        self.assertEqual(len({item.item_id for item in items}), 84)

    def test_values_are_normalized(self):
        items = self.load(
            f"{HEADER}\n item-001 , Modern Sofa ,Sofa,6.5,3.0,899, Modern ,Living Room\n"
        )
        self.assertEqual(items[0].item_id, "item-001")
        self.assertEqual(items[0].name, "Modern Sofa")
        self.assertEqual(items[0].category, "sofa")
        self.assertEqual(items[0].style, "modern")
        self.assertEqual(items[0].room_type, "living_room")

    def test_blank_lines_are_tolerated(self):
        items = self.load(f"{HEADER}\n\n{GOOD_ROW}\n\n")
        self.assertEqual(len(items), 1)

    def test_missing_column_is_rejected(self):
        problems = self.problems(
            "item_id,name,category,width_ft,depth_ft,style,room_type\n"
            "item-001,Modern Sofa,sofa,6.5,3.0,modern,living_room\n"
        )
        self.assertTrue(any("missing required column(s): price" in p for p in problems))

    def test_unexpected_and_duplicate_columns_are_rejected(self):
        problems = self.problems(f"{HEADER},color\n{GOOD_ROW},gray\n")
        self.assertTrue(any("unexpected column(s): color" in p for p in problems))
        problems = self.problems(f"{HEADER},price\n{GOOD_ROW},899\n")
        self.assertTrue(any("duplicate column" in p for p in problems))

    def test_empty_file_and_header_only_are_rejected(self):
        self.assertTrue(any("empty" in p for p in self.problems("")))
        self.assertTrue(any("no items" in p for p in self.problems(f"{HEADER}\n")))

    def test_duplicate_item_id_names_both_lines(self):
        problems = self.problems(f"{HEADER}\n{GOOD_ROW}\n{GOOD_ROW}\n")
        self.assertEqual(len(problems), 1)
        self.assertIn("line 3", problems[0])
        self.assertIn("duplicate item_id 'item-001'", problems[0])
        self.assertIn("first seen on line 2", problems[0])

    def test_bad_numbers_are_rejected_with_line_numbers(self):
        for bad in ("$899", "0", "-5", "nan", "inf", ""):
            row = GOOD_ROW.replace(",899,", f",{bad},")
            problems = self.problems(f"{HEADER}\n{row}\n")
            self.assertTrue(
                any(p.startswith("line 2: price") for p in problems), bad
            )

    def test_unknown_style_category_and_room_type_are_rejected(self):
        cases = [
            (GOOD_ROW.replace("modern", "art-deco"), "style"),
            (GOOD_ROW.replace("sofa", "beanbag"), "category"),
            (GOOD_ROW.replace("living_room", "kitchen"), "room_type"),
        ]
        for row, field in cases:
            problems = self.problems(f"{HEADER}\n{row}\n")
            self.assertTrue(any(f"line 2: {field}" in p for p in problems), field)

    def test_empty_id_and_name_are_rejected(self):
        problems = self.problems(
            f"{HEADER}\n,Modern Sofa,sofa,6.5,3.0,899,modern,living_room\n"
            "item-002,,sofa,6.5,3.0,899,modern,living_room\n"
        )
        self.assertTrue(any("line 2: item_id is empty" in p for p in problems))
        self.assertTrue(any("line 3: name is empty" in p for p in problems))

    def test_wrong_field_count_is_rejected(self):
        problems = self.problems(f"{HEADER}\n{GOOD_ROW},extra\n")
        self.assertTrue(any("more fields" in p for p in problems))
        problems = self.problems(f"{HEADER}\nitem-001,Modern Sofa,sofa\n")
        self.assertTrue(any("fewer fields" in p for p in problems))

    def test_all_problems_are_reported_at_once(self):
        # One bad file, three separate mistakes: the error should list
        # every one so the catalog can be fixed in a single pass.
        problems = self.problems(
            f"{HEADER}\n"
            "item-001,Modern Sofa,sofa,6.5,3.0,-1,modern,living_room\n"
            "item-001,Copy Sofa,sofa,6.5,3.0,899,modern,living_room\n"
            "item-003,Odd Chair,armchair,2.0,2.0,199,art-deco,both\n"
        )
        self.assertEqual(len(problems), 3)


if __name__ == "__main__":
    unittest.main()
