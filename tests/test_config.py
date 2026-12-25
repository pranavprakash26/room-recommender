import tempfile
import unittest
from pathlib import Path

from config import BASE_DIR, Settings, load_settings, parse_dotenv


class LoadSettingsTest(unittest.TestCase):
    def test_defaults_match_previous_hardcoded_values(self):
        settings = load_settings({})
        self.assertEqual(settings.vision_provider, "local")
        self.assertFalse(settings.uses_vision_api)
        self.assertIsNone(settings.vision_api_key)
        self.assertEqual(settings.catalog_path, BASE_DIR / "data" / "catalog.csv")
        self.assertEqual(settings.feedback_path, BASE_DIR / "data" / "feedback.csv")
        self.assertEqual((settings.min_photos, settings.max_photos), (2, 4))
        self.assertEqual((settings.min_room_ft, settings.max_room_ft), (6.0, 40.0))
        self.assertEqual((settings.min_budget, settings.max_budget), (100.0, 20_000.0))

    def test_env_overrides_are_parsed_to_types(self):
        settings = load_settings(
            {
                "MIN_PHOTOS": "1",
                "MAX_PHOTOS": "6",
                "MAX_BUDGET": "5000.50",
                "CATALOG_PATH": "data/other.csv",
            }
        )
        self.assertEqual(settings.min_photos, 1)
        self.assertEqual(settings.max_photos, 6)
        self.assertEqual(settings.max_budget, 5000.50)
        # Relative paths resolve against the project root, not the cwd.
        self.assertEqual(settings.catalog_path, BASE_DIR / "data" / "other.csv")

    def test_absolute_path_is_kept_as_is(self):
        settings = load_settings({"FEEDBACK_PATH": "/tmp/feedback.csv"})
        self.assertEqual(settings.feedback_path, Path("/tmp/feedback.csv"))

    def test_blank_values_fall_back_to_defaults(self):
        settings = load_settings({"VISION_MODEL": "  ", "MIN_PHOTOS": ""})
        self.assertIsNone(settings.vision_model)
        self.assertEqual(settings.min_photos, 2)

    def test_non_numeric_value_names_the_variable(self):
        with self.assertRaisesRegex(ValueError, "MAX_PHOTOS must be an integer"):
            load_settings({"MAX_PHOTOS": "four"})
        with self.assertRaisesRegex(ValueError, "MIN_BUDGET must be a number"):
            load_settings({"MIN_BUDGET": "cheap"})

    def test_inverted_ranges_are_rejected(self):
        for env in (
            {"MIN_PHOTOS": "5", "MAX_PHOTOS": "2"},
            {"MIN_PHOTOS": "0"},
            {"MIN_ROOM_FT": "30", "MAX_ROOM_FT": "10"},
            {"MIN_BUDGET": "-5"},
            {"MIN_BUDGET": "9000", "MAX_BUDGET": "100"},
        ):
            with self.subTest(env=env), self.assertRaises(ValueError):
                load_settings(env)

    def test_remote_provider_requires_key_and_model(self):
        with self.assertRaisesRegex(ValueError, "VISION_API_KEY is required"):
            load_settings({"VISION_PROVIDER": "vision-api"})
        with self.assertRaisesRegex(ValueError, "VISION_MODEL is required"):
            load_settings(
                {"VISION_PROVIDER": "vision-api", "VISION_API_KEY": "test-key"}
            )
        settings = load_settings(
            {
                "VISION_PROVIDER": "Vision-API",
                "VISION_API_KEY": "test-key",
                "VISION_MODEL": "some-model",
            }
        )
        self.assertTrue(settings.uses_vision_api)
        self.assertEqual(settings.vision_provider, "vision-api")

    def test_api_key_never_appears_in_repr(self):
        settings = load_settings(
            {
                "VISION_PROVIDER": "vision-api",
                "VISION_API_KEY": "super-secret-value",
                "VISION_MODEL": "some-model",
            }
        )
        self.assertNotIn("super-secret-value", repr(settings))

    def test_settings_are_immutable(self):
        with self.assertRaises(Exception):
            load_settings({}).min_photos = 9  # type: ignore[misc]


class DotenvTest(unittest.TestCase):
    def test_parse_dotenv_handles_comments_quotes_and_export(self):
        values = parse_dotenv(
            "# comment\n"
            "\n"
            "VISION_MODEL='quoted-model'\n"
            'export MAX_PHOTOS="6"\n'
            "MIN_PHOTOS=1\n"
        )
        self.assertEqual(
            values,
            {"VISION_MODEL": "quoted-model", "MAX_PHOTOS": "6", "MIN_PHOTOS": "1"},
        )

    def test_parse_dotenv_rejects_malformed_line_without_leaking_it(self):
        with self.assertRaises(ValueError) as caught:
            parse_dotenv("this line has no equals sign and a secret")
        self.assertIn("line 1", str(caught.exception))
        self.assertNotIn("secret", str(caught.exception))

    def test_env_file_fills_gaps_but_environment_wins(self):
        with tempfile.TemporaryDirectory() as tmp:
            env_file = Path(tmp) / ".env"
            env_file.write_text("MAX_PHOTOS=6\nMIN_PHOTOS=1\n", encoding="utf-8")
            settings = load_settings({"MAX_PHOTOS": "3"}, env_file=env_file)
        self.assertEqual(settings.max_photos, 3)  # environment wins
        self.assertEqual(settings.min_photos, 1)  # file fills the gap


class SettingsValidationTest(unittest.TestCase):
    def test_direct_construction_is_validated_too(self):
        with self.assertRaises(ValueError):
            Settings(min_photos=4, max_photos=2)


if __name__ == "__main__":
    unittest.main()
