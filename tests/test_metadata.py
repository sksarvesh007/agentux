"""Keep the public project links and social cards consistent."""

import json
import unittest
from html.parser import HTMLParser
from pathlib import Path


class Head(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags = {}
        self.schema = []
        self.read_schema = False

    def handle_starttag(self, tag, attrs):
        data = dict(attrs)
        if tag == "meta":
            self.tags[data.get("property") or data.get("name")] = data.get("content")
        if tag == "link" and data.get("rel") == "canonical":
            self.tags["canonical"] = data["href"]
        self.read_schema = data.get("type") == "application/ld+json"

    def handle_data(self, data):
        if self.read_schema:
            self.schema.append(json.loads(data))

    def handle_endtag(self, tag):
        self.read_schema = False


class Metadata(unittest.TestCase):
    def test_share_cards(self):
        head = Head()
        head.feed(Path("docs/index.html").read_text(encoding="utf8"))
        tags = head.tags
        url = "https://sksarvesh007.github.io/agentux/"
        self.assertEqual(tags["canonical"], url)
        self.assertEqual(tags["og:url"], url)
        self.assertEqual(tags["twitter:card"], "summary_large_image")
        for prefix in ["og", "twitter"]:
            self.assertEqual(tags[f"{prefix}:image"], url + "preview.jpg")
            self.assertEqual(tags[f"{prefix}:description"], tags["description"])
            self.assertTrue(tags[f"{prefix}:image:alt"])
        self.assertTrue(Path("docs/preview.jpg").is_file())
        project = next(x for x in head.schema if x["@type"] == "SoftwareSourceCode")
        self.assertEqual(project["url"], url)
        self.assertEqual(project["image"], tags["og:image"])
        self.assertEqual(
            project["codeRepository"], "https://github.com/sksarvesh007/agentux"
        )

    def test_sitemap_and_articles(self):
        from xml.etree import ElementTree

        root = Path("docs")
        base = "https://sksarvesh007.github.io/agentux/"
        home = (root / "index.html").read_text(encoding="utf8")
        pages = {base}
        for path in root.glob("*/index.html"):
            slug = path.parent.name + "/"
            pages.add(base + slug)
            self.assertIn(f'href="{slug}"', home)
            article = Head()
            article.feed(path.read_text(encoding="utf8"))
            self.assertEqual(article.tags["canonical"], base + slug)
            self.assertEqual(article.tags["og:url"], base + slug)
            self.assertEqual(article.schema[0]["url"], base + slug)
        xml = ElementTree.parse(root / "sitemap.xml")
        self.assertEqual({node.text for node in xml.findall(".//{*}loc")}, pages)
