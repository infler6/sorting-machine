"""Deployment-page parity, tour navigation, and release-target checks."""
from html.parser import HTMLParser
from pathlib import Path
import re
import unittest


ROOT = Path(__file__).parents[1]
SOURCE = ROOT / "site" / "source.html"
OUTPUTS = (ROOT / "index.html", ROOT / "indexupdatedsrmachine3.html")
APP_SOURCE = ROOT / "src" / "sorting_machine.py"


class PageInventory(HTMLParser):
    def __init__(self):
        super().__init__()
        self.sections = []
        self.chapters = []
        self.downloads = []
        self.in_chapters = False

    def handle_starttag(self, tag, raw):
        attrs = dict(raw)
        if tag == "nav" and "chapters" in attrs.get("class", "").split():
            self.in_chapters = True
        if tag == "section" and "id" in attrs:
            self.sections.append(attrs["id"])
        if tag == "a":
            if self.in_chapters:
                self.chapters.append(attrs.get("href"))
            if "data-download" in attrs:
                self.downloads.append(attrs)

    def handle_endtag(self, tag):
        if tag == "nav" and self.in_chapters:
            self.in_chapters = False


class WebsiteTests(unittest.TestCase):
    def test_generated_pages_match_single_source(self):
        source = SOURCE.read_bytes()
        for output in OUTPUTS:
            with self.subTest(output=output.name):
                self.assertEqual(output.read_bytes(), source)

    def test_eleven_chapters_resolve_to_sections(self):
        page = PageInventory()
        page.feed(SOURCE.read_text(encoding="utf-8"))
        self.assertEqual(len(page.sections), 11)
        self.assertEqual(page.chapters, ["#" + section for section in page.sections])

    def test_both_buttons_use_versioned_installer(self):
        page = PageInventory()
        page.feed(SOURCE.read_text(encoding="utf-8"))
        self.assertEqual(len(page.downloads), 2)
        version = re.search(r'^APP_VERSION\s*=\s*"([^"]+)"',
                            APP_SOURCE.read_text(encoding="utf-8"), re.MULTILINE).group(1)
        expected = ("https://github.com/infler6/sorting-machine/releases/download/"
                    f"v{version}/Sorting-Machine-Setup.exe")
        self.assertEqual([item["href"] for item in page.downloads], [expected, expected])
        self.assertEqual([item["download"] for item in page.downloads],
                         ["Sorting-Machine-Setup.exe"] * 2)

    def test_reduced_motion_and_keyboard_routes_exist(self):
        content = SOURCE.read_text(encoding="utf-8")
        self.assertIn('matchMedia("(prefers-reduced-motion: reduce)")', content)
        self.assertIn('reduced.addEventListener("change"', content)
        self.assertIn("cancelAnimationFrame(frame)", content)
        self.assertIn('case "Home"', content)
        self.assertIn('case "End"', content)
        self.assertIn('e.key === "Escape"', content)
        self.assertIn(":focus-visible", content)


if __name__ == "__main__":
    unittest.main()
