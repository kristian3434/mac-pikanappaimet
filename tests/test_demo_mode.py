import importlib.util
import os
import unittest
from pathlib import Path


APP_PATH = Path(__file__).resolve().parents[1] / "pikanappaimet.py"
os.environ["PIKANAPPAIMET_ENABLE_LIVE_API"] = "0"

SPEC = importlib.util.spec_from_file_location("pikanappaimet", APP_PATH)
APP = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(APP)


class DemoModeTests(unittest.TestCase):
    def test_demo_mode_is_default_and_mocked(self):
        settings = APP.AI_MODELS[APP.DEMO_MODEL_NAME]
        self.assertTrue(settings["mock"])
        self.assertIsNone(settings["url"])

    def test_fake_demo_key_is_the_only_accepted_demo_key(self):
        self.assertTrue(APP.demo_api_avain_kelvollinen(APP.DEMO_API_KEY))
        self.assertFalse(APP.demo_api_avain_kelvollinen("oikea-tai-muu-avain"))
        self.assertFalse(APP.demo_api_avain_kelvollinen(None))

    def test_live_providers_are_hidden_by_default(self):
        for provider in ("Gemini", "Claude", "ChatGPT"):
            self.assertNotIn(provider, APP.AI_MODELS)

    def test_key_mask_does_not_echo_full_value(self):
        masked = APP.peita_api_avain(APP.DEMO_API_KEY)
        self.assertNotEqual(masked, APP.DEMO_API_KEY)
        self.assertTrue(masked.startswith("demo"))
        self.assertTrue(masked.endswith("ikea"))


if __name__ == "__main__":
    unittest.main()
