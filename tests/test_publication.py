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
        self.task_cells = []

    def handle_starttag(self, tag, attrs):
        if tag == "td" and "data-name" in dict(attrs):
            self.task_cells.append(dict(attrs)["data-name"])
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
            self.assertEqual(len(files), 6)
            for svg in files:
                root = ET.parse(svg).getroot()
                self.assertEqual(root.get('width'), '2000')
                self.assertTrue(root.find('{*}image').get('href').startswith('data:image/png;base64,'))
                self.assertTrue(root.find('{*}title').text)
            self.assertIn('25 / 27', files[3].read_text())
            self.assertIn("59.4%", files[4].read_text())
            self.assertIn("156.0", files[5].read_text())
            radar = ET.parse(files[1]).getroot()
            labels = [node.text for node in radar.findall('{*}text')]
            self.assertEqual([v for v in labels if v.endswith(' cached')],
                             ['84.2% cached', '69.6% cached', '93.1% cached'])
            for number in ('19,963', '27,564', '14,507', '4,756', '7,169', '2,410'):
                self.assertIn(number, labels)
            self.assertEqual(len(radar.findall('{*}polygon')), 9)
            self.assertIn('+138.11 s', files[2].read_text())

    def test_results_board(self):
        page = (SUITE/'status.html').read_text()
        classes = [set(value.split()) for value in re.findall(r'<tr class="([^"]*)">',page)]
        self.assertEqual(len(classes), 9)
        self.assertEqual(sum('fixed' in row for row in classes), 3)
        self.assertEqual(sum('scored' in row for row in classes), 3)
        self.assertEqual(sum({'fixed','scored'} <= row for row in classes), 2)
        parsed = Preview()
        parsed.feed(page)
        self.assertEqual(parsed.task_cells, ["Tools", "Review", "Repair"] * 9)
        self.assertEqual(page.count('type="radio"'), 4)
        for path in re.findall(r'(?:href|src)="([^"]+)"',page):
            if not path.startswith('https://'):
                self.assertTrue((SUITE/path).is_file(), path)

    def test_paper_and_scenarios(self):
        from tools.research import paper
        page = paper()
        self.assertEqual(page.count('<figure>'), 6)
        self.assertIn('3,312.56', page)
        self.assertIn('5,572.42', page)
        self.assertNotIn('**', page)
        for anchor in re.findall('href="#([^"]+)"', page):
            self.assertIn('id="'+anchor+'"', page)
        import csv
        rows = list(csv.DictReader((SUITE/'results.csv').read_text().splitlines()))
        def pairs(review, repair):
            def delivered(task, seconds):
                return {(r['Model'], r['Harness']) for r in rows
                        if r['Task']==task and r['Status'] in ('scored','accepted')
                        and float(r['Seconds'])<=seconds}
            return delivered('L2',review) & delivered('L3',repair)
        self.assertEqual(len(pairs(600,1200)),2)
        self.assertEqual(pairs(480,1200),{('glimmer','codex')})
        self.assertEqual(pairs(600,360),{('glimmer','opencode')})
        self.assertFalse(pairs(480,360))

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
