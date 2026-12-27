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
<title>Would I give a local coding agent the next ticket? | Harvey Gill</title>
<style>
body{margin:2.5rem auto;padding:0 6%;max-width:730px;color:#192930;font:clamp(18px,3vw,21px)/1.62 Georgia,serif}
header{border-top:4px solid #00685e;padding-top:14px;font:700 14px system-ui;color:#00685e;letter-spacing:.06em}
h1,h2{font:700 clamp(34px,6vw,54px)/1.07 Georgia,serif;letter-spacing:-.035em;margin-bottom:.4em}
h2{font-size:1.65em;margin-top:2em}img{display:block;width:100%;height:auto}
a{color:#00685e;text-underline-offset:3px}h1+p{color:#526168;margin-top:0}
h1+p+p{border-left:3px solid #00685e;padding-left:1em}
p:has(img){margin:2rem -5% 0}img{border-radius:8px}h1+p{font:1.12em/1.5 Georgia,serif}article>p:last-child{margin-top:2.5rem} @media print{p:has(img){break-inside:avoid;break-after:avoid}}p:has(img)+p,p:last-child{font:16px/1.5 system-ui;color:#485f74;border-bottom:1px solid #dce3e4;padding-bottom:16px}
</style><article><header>RESEARCH ESSAYS WITH CODE &nbsp; / &nbsp; Harvey Gill</header>''']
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
    shutil.copyfile(ROOT/'LICENSE', dest/'LICENSE')
    rights = (ROOT/'docs/RIGHTS.md').read_text().replace('(../LICENSE)', '(LICENSE)')
    (dest/'RIGHTS.md').write_text(rights)
    print(dest/'index.html')
