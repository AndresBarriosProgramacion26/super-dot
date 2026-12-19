from html.parser import HTMLParser
from pathlib import Path
import unittest


class Landmarks(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.nav = False
        self.links = []
        self.targets = []
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "nav":
            self.nav = attrs.get("aria-label") == "Secciones de Super Dot"
        if self.nav and tag == "a":
            self.links.append(attrs.get("href"))
        if attrs.get("id"):
            self.targets.append((attrs["id"], tag, attrs.get("tabindex")))

    def handle_endtag(self, tag):
        if tag == "nav":
            self.nav = False


class SectionNavigationTests(unittest.TestCase):
    def test_links_are_native_and_point_to_unique_focusable_headings(self):
        html = Path(__file__).with_name("index.html").read_text(encoding="utf-8")
        parsed = Landmarks(html)
        self.assertEqual(parsed.links, ["#conversation-heading", "#tasks-heading", "#reminders-heading"])
        for link in parsed.links:
            matches = [entry for entry in parsed.targets if entry[0] == link[1:]]
            self.assertEqual(matches, [(link[1:], "h2", "-1")])
