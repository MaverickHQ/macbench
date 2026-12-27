"""Draw four standalone SVG figures from verified results with the standard library."""
from pathlib import Path
import sys
import argparse
import base64
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import published

INK = '#172f3a'
MUTED = '#485f74'
TEAL = '#00685e'
BLUE = '#30568f'
SCALE = 2
CLIENTS = {'claude': 'Claude Code', 'codex': 'Codex', 'opencode': 'OpenCode'}


def label(x, y, value, size=18, color=INK, bold=False, anchor='lm'):
    attrs = {'x': str(x), 'y': str(y), 'font-size': str(size), 'fill': color,
             'font-weight': 'bold' if bold else 'normal',
             'text-anchor': {'lm': 'start', 'mm': 'middle', 'rm': 'end'}[anchor],
             'dy': '0.34em'}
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
    rect(44,17,6,36,TEAL)
    label(62,35,'MACBENCH LITE',18,TEAL,True)
    label(252,35,f'FIG. 0{n}',16,TEAL,True)
    label(44,89,title,37,INK,True)
    label(44,130,deck,22,MUTED)


def save(name, note):
    h = int(canvas.get('height')) // SCALE
    rect(44,h-78,912,1,'#ccd9e0')
    label(44,h-53,note,18,INK)
    label(44,h-23,'MacBench Lite   /   32 GB M6   /   results.csv   /   © 2026 MaverickHQ · CC BY 4.0 · Logo reserved',15,MUTED)
    ET.ElementTree(canvas).write(output/(name+'.svg'), encoding='utf-8', xml_declaration=True)


def matrix(rows):
    start(1,'One project, nine ways to run it','Each row pairs a local model with a coding client. Times are task deadlines.',782)
    for x, text in [(44,'Model'),(181,'Client'),(421,'Tools · 3 min'),(637,'Review · 10 min'),(853,'Repair · 20 min')]:
        label(x,176,text,18,MUTED,True,'lm' if x<300 else 'mm')
    names = {'timeout':'Timeout','blocked':'Blocked','infrastructure':'Infrastructure',
             'repetition':'Repetition','context_limit':'Context limit','accepted':'Pass'}
    for m, model in enumerate(('glm','cascade','glimmer')):
        for i, client in enumerate(CLIENTS):
            y = 215 + 53*(3*m+i) + 14*m
            if i == 0:
                label(44,y,'GLM' if not m else model.title(),22,INK,True)
            label(181,y,CLIENTS[client],21)
            for j in range(3):
                row, = [r for r in rows if (r[2],r[0],r[3])==(model,client,f'L{j+1}')]
                status = row[4]
                bg, fg = {'accepted':('#d6f3ec',TEAL),'scored':('#e2edff',BLUE),
                          'blocked':('#edf0f3',MUTED)}.get(status,('#fff0de','#86450e'))
                x = 421+216*j
                rect(x-103,y-23,206,46,bg,7)
                label(x,y,(str(row[6])+' / 10') if status=='scored' else names[status],21,fg,True,'mm')
    save('01-outcomes','25 tasks started. GLM timed out on OpenCode qualification, so two tasks never started.')


def analysis(rows):
    start(2,'Three reviews made the deadline','Time taken to submit a review against the ten-minute limit.',620)
    for minute in (0, 2, 4, 6, 8, 10):
        x = 44 + 76 * minute
        rect(x,188,1,312,'#d3dfe4')
        label(x,524,f'{minute} min',18,MUTED,False,'mm' if minute else 'lm')
    label(896,176,'SCORE',18,MUTED,True,'mm')
    graded = sorted((r for r in rows if r[4]=='scored'),key=lambda r:float(r[5]))
    for i,r in enumerate(graded):
        y = 210 + i*111
        rect(42,y-20,765,40,'white')
        label(44,y,('GLM' if r[2]=='glm' else 'Glimmer')+'  /  '+CLIENTS[r[0]],25,INK,True)
        label(804,y,f'{float(r[5]):.2f} s',23,INK,True,'rm')
        rect(44,y+30,760,18,'#e7edf0',4)
        rect(44,y+30,float(r[5])/600*760,18,BLUE,4)
        rect(840,y-10,114,68,'#def3ed',8)
        label(897,y+24,f'{r[6]}/10',30,TEAL,True,'mm')
    save('02-analysis','One GPT judge scored five dimensions. Five attempts produced no gradeable answer.')


def repairs(rows):
    start(3,'One defect, two starting points','The same position on the timeline calls for two different behaviours.',760)
    rect(44,165,912,208,'#edf5f4',12)
    for i, (action, point, x) in enumerate([('Play','Release year',360),('Resume','Paused year',689)]):
        y = 224 + 87*i
        label(68,y,action,26,INK,True)
        rect(250,y-2,652,4,'#a3bdc0')
        for tick in range(250,903,81):
            rect(tick,y-6,2,12,'#a3bdc0')
        ET.SubElement(canvas,'circle',cx=str(x),cy=str(y),r='11',fill=TEAL)
        label(x,y-28,point,21,TEAL,True,'mm')
    label(44,419,'GLIMMER    /    TIME TO ACCEPTED PATCH',19,TEAL,True)
    passed = sorted((r for r in rows if r[3]=='L3' and r[4]=='accepted'),key=lambda r:float(r[5]))
    for i,r in enumerate(passed):
        y = 479+i*71
        label(44,y,CLIENTS[r[0]],24,INK,True)
        rect(245,y-12,float(r[5])*1.2,24,TEAL,3)
        label(264+float(r[5])*1.2,y,f'{float(r[5]):.2f} s',23,INK,True)
    save('03-repair','All three patches passed 1,014 checks on one defect. Timeline positions are illustrative.')


def dashboard(rows):
    start(4,'What I would use on this project','Exploratory study   /   3 models   /   3 clients   /   one attempt per started task',765)
    started = [r for r in rows if r[4] != 'blocked']
    cards = [('Tasks started', len(started), len(rows))]
    for task, name, outcome in [('L1','Qualified','accepted'),('L2','Reviews graded','scored'),('L3','Repairs passed','accepted')]:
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
    save('04-summary','Two tasks were blocked. One judge scored the reviews. All repairs tested one defect.')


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
