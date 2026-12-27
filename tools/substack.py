"""Build a local HTML reading copy and standalone figure files. No network calls."""
from html import escape
from pathlib import Path
import re
import shutil
import sys

ROOT = Path(__file__).resolve().parents[1]
STUDY = ROOT/'studies/suite'
sys.path.insert(0, str(STUDY))
from compose import article


def render(text):
    out = ['''<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>MacBench Lite | Reading copy</title>
<style>body{margin:3rem auto;padding:0 5%;max-width:780px;color:#152c43;font:21px/1.6 Georgia,serif}
h1,h2{font:700 clamp(1.65rem,4vw,2.4rem)/1.15 system-ui;letter-spacing:-.03em}
h2{font-size:1.65rem;margin-top:2.3em}img{width:100%;height:auto}
a{color:#00685e}p:has(img){margin:2rem 0 0}p:has(img)+p{font:16px/1.5 system-ui;color:#485f74}</style><article>''']
    for block in text.strip().split('\n\n'):
        block = escape(block)
        image = re.fullmatch(r'!\[(.*?)\]\((figures/[\w.-]+\.png)\)',block)
        if image:
            out.append(f'<p><img src="{image[2]}" alt="{image[1]}"></p>')
        elif block.startswith('## '):
            out.append(f'<h2>{block[3:]}</h2>')
        elif block.startswith('# '):
            out.append(f'<h1>{block[2:]}</h1>')
        else:
            block = re.sub(r'\[(.*?)\]\((https://[^)]+)\)',r'<a href="\2">\1</a>',block)
            block = re.sub(r'\*([^*]+)\*',r'<em>\1</em>',block)
            out.append(f'<p>{block}</p>')
    return '\n'.join(out+['</article></html>'])


if __name__ == '__main__':
    text = article()
    if text != (STUDY/'SUBSTACK.md').read_text():
        sys.exit('Run compose.py before exporting')
    dest = ROOT/'.local/research/substack'
    (dest/'figures').mkdir(parents=True, exist_ok=True)
    page = render(text)
    for name in re.findall(r'src="(figures/[^"]+)"',page):
        shutil.copyfile(STUDY/name,dest/name)
    (dest/'index.html').write_text(page)
    (dest/'SUBSTACK.md').write_text(text)
    print(dest/'index.html')
