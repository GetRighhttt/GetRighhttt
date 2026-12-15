import unittest

from render import count_repositories, readme_platforms


class PortfolioTest(unittest.TestCase):
    def test_new_public_app(self):
        manifest = dict(apps={}, coursework_and_demos={}, language_practice={},
                        profile_and_config={})
        repo = dict(id=1, name="New", fork=False,
                    readme="A game for iPhone, iPad and Android.")
        counts, platforms = count_repositories([repo], manifest)
        self.assertEqual(counts, {"apps": 1})
        self.assertEqual(platforms, {"iOS": 1, "Android": 1})

    def test_development_and_future_targets(self):
        text = "Use Xcode on macOS. The app targets iOS. Android app coming soon."
        self.assertEqual(readme_platforms(text, True), {"iOS"})

    def test_platform_label_overrides_prose(self):
        text = "This began as an Android app.\n**Platforms:** iPhone, Mac"
        self.assertEqual(readme_platforms(text, False), {"iOS", "Desktop"})

    def test_unclear_project(self):
        self.assertFalse(readme_platforms("An Android Studio tutorial", False))


if __name__ == "__main__":
    unittest.main()
