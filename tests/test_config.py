import os
import unittest
from app.config import Settings

class TestSettings(unittest.TestCase):
    def test_settings_default_fallback(self):
        # Clear environment variables if they exist to test defaults
        old_provider = os.environ.pop("LLM_PROVIDER", None)
        try:
            settings_obj = Settings.load_from_env()
            self.assertEqual(settings_obj.llm_provider, "groq")
            self.assertEqual(settings_obj.llm_temperature, 0.0)
            self.assertEqual(settings_obj.llm_seed, 42)
        finally:
            if old_provider is not None:
                os.environ["LLM_PROVIDER"] = old_provider

    def test_settings_load_from_env(self):
        # Set custom environment variables
        os.environ["LLM_PROVIDER"] = "openai"
        os.environ["LLM_API_KEY"] = "sk-test123"
        os.environ["LLM_MODEL"] = "gpt-4o"
        os.environ["LLM_TEMPERATURE"] = "0.5"
        os.environ["BOT_TEAM_MEMBERS"] = "Alice, Bob, Charlie"
        
        try:
            settings_obj = Settings.load_from_env()
            self.assertEqual(settings_obj.llm_provider, "openai")
            self.assertEqual(settings_obj.llm_api_key, "sk-test123")
            self.assertEqual(settings_obj.llm_model, "gpt-4o")
            self.assertEqual(settings_obj.llm_temperature, 0.5)
            self.assertEqual(settings_obj.bot_team_members, ["Alice", "Bob", "Charlie"])
        finally:
            # Clean up
            os.environ.pop("LLM_PROVIDER", None)
            os.environ.pop("LLM_API_KEY", None)
            os.environ.pop("LLM_MODEL", None)
            os.environ.pop("LLM_TEMPERATURE", None)
            os.environ.pop("BOT_TEAM_MEMBERS", None)

    def test_settings_team_members_json_parsing(self):
        os.environ["BOT_TEAM_MEMBERS"] = '["Alice", "Bob"]'
        try:
            settings_obj = Settings.load_from_env()
            self.assertEqual(settings_obj.bot_team_members, ["Alice", "Bob"])
        finally:
            os.environ.pop("BOT_TEAM_MEMBERS", None)

if __name__ == "__main__":
    unittest.main()
