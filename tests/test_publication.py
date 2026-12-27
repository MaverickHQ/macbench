"""Guard publication links and the separate newsletter edition offline."""
from html.parser import HTMLParser
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]
SUITE = ROOT / "studies/suite"


class Preview(HTMLParser):
    def __init__(self):
        super().__init__()
        self.images = []

    def handle_starttag(self, tag, attrs):
        if tag == "img":
            self.images.append(dict(attrs))


class Publication(unittest.TestCase):
    def test_local_links(self):
        pages = [ROOT/"README.md", *ROOT.glob("docs/*.md"), *ROOT.glob(".github/*.md"), ROOT/"studies/README.md",
                 ROOT/"docs/publication.md", *SUITE.rglob("*.md")]
        for page in pages:
            for link in re.findall(r'\]\(([^)]+)\)', page.read_text()):
                if link.startswith(("https://", "http://", "#")):
                    continue
                with self.subTest(page=page.name, link=link):
                    self.assertTrue((page.parent/link.split("#")[0]).exists())

    def test_offline_charts(self):
        import subprocess
        import sys
        import tempfile
        import xml.etree.ElementTree as ET
        with tempfile.TemporaryDirectory() as folder:
            subprocess.run([sys.executable, '-IBS', str(SUITE/'figures.py'),
                            '--out', folder], check=True, cwd=folder)
            files = sorted(Path(folder).glob('*.svg'))
            self.assertEqual(len(files), 4)
            for svg in files:
                root = ET.parse(svg).getroot()
                self.assertEqual(root.get('width'), '2000')
                self.assertTrue(root.find('{*}image').get('href').startswith('data:image/png;base64,'))
                self.assertTrue(root.find('{*}title').text)
            self.assertIn('25 / 27', files[-1].read_text())

    def test_newsletter(self):
        from tools.substack import article, render
        text = article()
        self.assertEqual(text, (SUITE/"SUBSTACK.md").read_text())
        parsed = Preview()
        parsed.feed(render(text))
        self.assertEqual(len(parsed.images), 4)
        for image in parsed.images:
            self.assertTrue(image["alt"].strip())
            self.assertTrue((SUITE/image["src"]).is_file())
