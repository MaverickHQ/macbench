"""Build the offline reading copies and portable publication archives from reviewed sources."""
from html import escape
from pathlib import Path
from string import Template
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo
import hashlib
import re
import subprocess
import sys
import tempfile

TOOLS = Path(__file__).resolve().parent
ROOT = TOOLS.parent
SUITE = ROOT/'studies/suite'
DEST = ROOT/'.local/research'
LINKS = {'status.html':'results.html', 'SUBSTACK.md':'substack/index.html'}


def inline(text):
    def link(match):
        label, dest = match.groups()
        if not re.fullmatch(r'https://[^"<> ]+|[a-zA-Z0-9_./-]+', dest):
            raise ValueError(dest)
        return '<a href="'+LINKS.get(dest,dest)+'">'+label+'</a>'
    line = re.sub(r'\[([^\]]+)\]\(([^)]+)\)', link, escape(text))
    line = re.sub(r'\*\*([^*]+)\*\*', r'<strong>\1</strong>', line)
    return re.sub(r'`([^`]+)`',r'<code>\1</code>',line)


def paper():
    """Render the headings, paragraphs, data tables and captioned images in PAPER.md."""
    logo,title,deck,byline,links,*blocks = (SUITE/'PAPER.md').read_text().strip().split('\n\n')
    article, toc = [], []
    for block in blocks:
        if block.startswith('## '):
            heading = escape(block[3:])
            anchor = re.sub(r'[^a-z0-9]+','-',heading.lower()).strip('-')
            toc.append(f'<a href="#{anchor}"><span>{len(toc)+1:02}</span>{heading}</a>')
            article.append(f'<h2 id="{anchor}">{heading}</h2>')
        elif block.startswith('### '):
            article.append('<h3>'+inline(block[4:])+'</h3>')
        elif block.startswith('|'):
            head, separator, *rows = block.splitlines()
            def cells(row, header=False):
                if row.count('|') != head.count('|'):
                    raise ValueError(row)
                out = []
                for i,v in enumerate(row.strip('|').split('|')):
                    tag = 'th' if header or i==0 else 'td'
                    out.append(f'<{tag}>{inline(v.strip())}</{tag}>')
                return '<tr>'+''.join(out)+'</tr>'
            article.append('<div class="scroll" tabindex="0"><table><thead>'+cells(head,True)
                           +'</thead><tbody>'+''.join(cells(r) for r in rows)+'</tbody></table></div>')
        elif block.startswith('!['):
            alt,src = re.fullmatch(r'!\[(.+)\]\((figures/[\w.-]+\.png)\)',block).groups()
            article.append(f'<figure><a href="{src}"><img src="{src}" alt="{escape(alt)}"></a>')
        elif block.startswith('*Figure '):
            article.append('<figcaption>'+inline(block.strip('*'))+'</figcaption></figure>')
        elif block.startswith('©'):
            article.append('<footer>'+inline(block)+'</footer>')
        else:
            article.append('<p>'+inline(block)+'</p>')
    return Template((TOOLS/'paper.html.in').read_text()).substitute(
        title=escape(title[2:]), deck=inline(deck.strip('*')), byline=inline(byline.strip('*')),
        links=inline(links), contents=''.join(toc), article='\n'.join(article))


def pack(path, files):
    sums = ''.join(hashlib.sha256(raw).hexdigest()+'  '+name+'\n' for name,raw in sorted(files.items()))
    with ZipFile(path,'w') as archive:
        for name,raw in sorted({**files,'SHA256SUMS':sums.encode()}.items()):
            if b'/Users/' in raw or b'BEGIN PRIVATE KEY' in raw:
                raise ValueError(name)
            archive.writestr(ZipInfo(name),raw,compress_type=ZIP_DEFLATED)
    with ZipFile(path) as archive:
        if archive.testzip() is not None:
            raise ValueError(path)


def build():
    def run(script,*options):
        subprocess.run([sys.executable,'-IB',str(script),*options],check=True,cwd=ROOT)
    run(TOOLS/'substack.py')
    with tempfile.TemporaryDirectory() as folder:
        run(SUITE/'figures.py','--out',folder)
        vector = {f.name:f.read_bytes() for f in Path(folder).glob('*.svg')}
    images = {Path(name).stem+'.png':(SUITE/'figures'/(Path(name).stem+'.png')).read_bytes()
              for name in vector}
    notices = {n:(DEST/'substack'/n).read_bytes() for n in ('RIGHTS.md','LICENSE')}
    data = {n:(SUITE/n).read_bytes() for n in (
        'results.csv','experiment.json','extension.csv','baseline.json','METHOD.md','DATASET.md',
        'tasks.json','CONFIG.md','COVERAGE.md','README.md','macbench.png','PAPER.md')}
    board = (SUITE/'status.html').read_text().replace('href="PAPER.md"','href="paper.html"')
    site = {**data, **notices, 'results.html':board.encode(), 'index.html':board.encode(),
            'paper.html':paper().encode(), **{'figures/'+k:v for k,v in images.items()}}
    sub = {**notices, **{n:(DEST/'substack'/n).read_bytes() for n in ('SUBSTACK.md','index.html')}}
    for src in re.findall('src="(figures/[^"]+)"',sub['index.html'].decode()):
        sub[src] = site[src]
    site.update({'substack/'+k:v for k,v in sub.items()})
    for name,raw in site.items():
        if not name.endswith('.html'):
            continue
        for link in re.findall(r'(?:href|src)="([^"]+)"',raw.decode()):
            if not link.startswith(('https://','#')) and str(Path(name).parent/link) not in site:
                raise ValueError((name,link))
    for name,raw in site.items():
        (DEST/name).parent.mkdir(parents=True,exist_ok=True)
        (DEST/name).write_bytes(raw)
    pack(DEST/'MacBench-Lite-Substack.zip',sub)
    pack(DEST/'MacBench-Lite-Figures.zip',{**notices,**vector,**images,
         **{k:data[k] for k in ('results.csv','extension.csv','baseline.json')},
         'README.md':(SUITE/'figures/README.md').read_bytes()})
    pack(DEST/'MacBench-Lite-Site.zip',site)
    print(DEST/'paper.html')


if __name__=='__main__':
    build()
