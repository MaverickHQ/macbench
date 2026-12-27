"""Draw four standalone SVG figures from verified results with the standard library."""
from pathlib import Path
import sys
import argparse
import base64
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import published

INK = '#122b46'
MUTED = '#485f74'
TEAL = '#00685e'
BLUE = '#2656a5'
SCALE = 2
CLIENTS = {'claude': 'Claude Code', 'codex': 'Codex', 'opencode': 'OpenCode'}


def label(x, y, value, size=18, color=INK, bold=False, anchor='lm'):
    attrs = {'x': str(x), 'y': str(y), 'font-size': str(size), 'fill': color,
             'font-weight': 'bold' if bold else 'normal',
             'text-anchor': {'lm': 'start', 'mm': 'middle', 'rm': 'end'}[anchor],
             'dominant-baseline': 'central'}
    ET.SubElement(canvas, 'text', attrs).text = str(value)


def rect(x, y, w, h, fill, radius=0):
    ET.SubElement(canvas, 'rect', x=str(x), y=str(y), width=str(w), height=str(h),
                  fill=fill, rx=str(radius))


def start(n, title, deck, height):
    global canvas
    canvas = ET.Element('svg', {'xmlns': 'http://www.w3.org/2000/svg',
                               'width': str(1000*SCALE), 'height': str(height*SCALE),
                               'viewBox': f'0 0 1000 {height}',
                               'font-family': 'Arial, Helvetica, sans-serif'})
    ET.SubElement(canvas, 'title').text = title
    ET.SubElement(canvas, 'desc').text = deck
    rect(0,0,1000,height,'white')
    logo = base64.b64encode((HERE/'macbench.png').read_bytes()).decode('ascii')
    ET.SubElement(canvas, 'image', x='800', y='9', width='156', height='51',
                  href='data:image/png;base64,'+logo)
    label(44,37,'MACBENCH   /   LITE',16,TEAL,True)
    label(350,37,f'FIG. 0{n}',16,TEAL,True)
    label(44,89,title,34,INK,True)
    label(44,130,deck,20,MUTED)


def save(name, note):
    h = int(canvas.get('height')) // SCALE
    rect(44,h-78,912,1,'#ccd9e0')
    label(44,h-53,note,17,INK,True)
    label(44,h-23,'MacBench Lite   /   32 GB M6   /   results.csv   /   © 2026 MaverickHQ · CC BY 4.0 · Logo reserved',15,MUTED)
    ET.ElementTree(canvas).write(output/(name+'.svg'), encoding='utf-8', xml_declaration=True)


def matrix(rows):
    start(1,'One project, nine configurations','Each row pairs a local model with a coding client. Times are task deadlines.',782)
    for x, text in [(44,'Model'),(181,'Client'),(421,'Tools · 3 min'),(637,'Review · 10 min'),(853,'Repair · 20 min')]:
        label(x,176,text,18,MUTED,True,'lm' if x<300 else 'mm')
    names = {'timeout':'Timeout','blocked':'Blocked','infrastructure':'Infrastructure',
             'repetition':'Repetition','context_limit':'Context limit','accepted':'Pass'}
    for m, model in enumerate(('glm','cascade','glimmer')):
        for i, client in enumerate(CLIENTS):
            y = 215 + 53*(3*m+i) + 14*m
            if i == 0:
                label(44,y,'GLM' if not m else model.title(),22,INK,True)
            label(181,y,CLIENTS[client],19)
            for j in range(3):
                row, = [r for r in rows if (r[2],r[0],r[3])==(model,client,f'L{j+1}')]
                status = row[4]
                bg, fg = {'accepted':('#d6f3ec',TEAL),'scored':('#e2edff',BLUE),
                          'blocked':('#edf0f3',MUTED)}.get(status,('#fff0de','#86450e'))
                x = 421+216*j
                rect(x-103,y-23,206,46,bg,7)
                label(x,y,(str(row[6])+' / 10') if status=='scored' else names[status],19,fg,True,'mm')
    save('01-outcomes','25 tasks started. GLM timed out on OpenCode qualification, so two tasks never started.')


def analysis(rows):
    start(2,'The fastest review scored 4 out of 10','Only three of eight attempted reviews returned a gradeable answer.',525)
    label(44,185,'Model / client',18,MUTED,True)
    label(352,185,'Elapsed time · 600 s limit',18,MUTED,True)
    label(901,185,'Grade',18,MUTED,True,'mm')
    for i,r in enumerate(sorted((r for r in rows if r[4]=='scored'),key=lambda r:float(r[5]))):
        y = 246+i*72
        label(44,y,('GLM' if r[2]=='glm' else 'Glimmer')+' / '+CLIENTS[r[0]],21,INK,True)
        rect(352,y-11,357,22,'#e8eef3',4)
        rect(352,y-11,float(r[5])/600*357,22,BLUE,4)
        label(815,y,f'{float(r[5]):.2f} s',18,INK,False,'rm')
        label(901,y,f'{r[6]}/10',24,TEAL,True,'mm')
    save('02-analysis','A single GPT reviewer scored five dimensions. Unsubmitted answers received no score.')


def repairs(rows):
    start(3,'Glimmer repaired the defect with all three clients','Time to handoff for the three accepted patches. Lower is faster.',510)
    for i,r in enumerate(sorted((r for r in rows if r[3]=='L3' and r[4]=='accepted'),key=lambda r:float(r[5]))):
        y = 203+i*72
        label(44,y,CLIENTS[r[0]],22,INK,True)
        rect(245,y-16,float(r[5])*1.2,32,TEAL,4)
        label(258+float(r[5])*1.2,y,f'{float(r[5]):.2f} s',20,INK,True)
    for t in range(0,501,100):
        x = 245 + t*1.2
        rect(x,382,1,7,MUTED)
        label(x,405,str(t)+' s',16,MUTED,False,'mm')
    save('03-repair','Each patch passed 1,014 checks on the same bug. Five other attempts produced no accepted patch.')


def dashboard(rows):
    start(4,'What I would use on this project','Exploratory study   /   3 models   /   3 clients   /   one attempt per started task',765)
    started = [r for r in rows if r[4] != 'blocked']
    cards = [('Tasks started', len(started), len(rows))]
    for task, name, outcome in [('L1','Tool checks passed','accepted'),('L2','Reviews graded','scored'),('L3','Repairs passed','accepted')]:
        group = [r for r in started if r[3] == task]
        cards.append((name, sum(r[4] == outcome for r in group), len(group)))
    for i,(name,n,total) in enumerate(cards):
        x = 44+i*230
        rect(x,167,220,109,INK,8)
        label(x+17,196,name,18,'white',True)
        label(x+17,241,f'{n} / {total}',35,'#87ecda',True)
    label(45,316,'GLIMMER   /   THREE CLIENTS',16,TEAL,True)
    for x,head in [(45,'Client'),(335,'Review'),(580,'Review time'),(798,'Repair time')]:
        label(x,358,head,19,MUTED,True)
    for i,c in enumerate(CLIENTS):
        review, repair = [next(r for r in rows if r[0]==c and r[2]=='glimmer' and r[3]==task) for task in ('L2','L3')]
        y = 408 + 56*i
        rect(44,y-27,912,1,'#c9d7df')
        label(45,y,CLIENTS[c],22,INK,True)
        label(335,y,str(review[6])+' / 10' if review[4]=='scored' else review[4].title(),21,BLUE,True)
        for x,r in [(580,review),(798,repair)]:
            label(x,y,f'{float(r[5]):.2f} s',21,INK)
    rect(44,568,912,91,'#d6f3ec',8)
    label(62,594,'Review and repair together   /   Glimmer with Codex',22,TEAL,True)
    label(62,632,'Fastest accepted repair   /   Glimmer with Claude Code',22,TEAL,True)
    save('04-summary','Two tasks were blocked. One GPT judge scored the reviews. All repairs tested the same defect.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, default=Path('.local/figures'))
    output = parser.parse_args().out
    data = published.verify()
    output.mkdir(parents=True, exist_ok=True)
    matrix(data)
    analysis(data)
    repairs(data)
    dashboard(data)
