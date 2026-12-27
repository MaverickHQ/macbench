"""Draw six standalone SVG figures from verified results with the standard library."""
from pathlib import Path
import sys
import argparse
import base64
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import published

INK = '#11233e'
MUTED = '#495e78'
TEAL = '#00745d'
BLUE = '#344be0'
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


CLOUD = '#eff3f9'
LINE = '#d6dfeb'
MINT = '#a2f1d6'
RUST = '#a94019'
WHITE = '#ffffff'
MODELS = {'glm':'GLM', 'cascade':'Cascade', 'glimmer':'Glimmer'}


def polygon(points, fill, stroke='none', width=0, opacity=1):
    ET.SubElement(canvas, 'polygon', points=' '.join(f'{x},{y}' for x,y in points),
                  fill=fill, stroke=stroke, **{'stroke-width':str(width),'fill-opacity':str(opacity)})


def dot(x, y, radius, fill):
    ET.SubElement(canvas, 'circle', cx=str(x), cy=str(y), r=str(radius), fill=fill)


def start(n, topic, title, deck, height):
    global canvas
    canvas = ET.Element('svg', {'xmlns':'http://www.w3.org/2000/svg',
                               'width':str(1000*SCALE), 'height':str(height*SCALE),
                               'viewBox':f'0 0 1000 {height}',
                               'font-family':'Arial, Helvetica, sans-serif'})
    ET.SubElement(canvas, 'title').text = title
    ET.SubElement(canvas, 'desc').text = deck
    rect(0,0,1000,height,WHITE)
    rect(0,0,1000,185,INK)
    rect(0,0,1000,6,MINT)
    logo = base64.b64encode((HERE/'macbench.png').read_bytes()).decode('ascii')
    ET.SubElement(canvas, 'image', x='805', y='17', width='155', height='49',
                  href='data:image/png;base64,'+logo)
    label(40,42,f'0{n}    /    MACBENCH LITE     +     {topic.upper()}',18,MINT,True)
    label(40,98,title,41,WHITE,True)
    label(40,148,deck,23,'#dde7f7')


def save(name, note):
    h = int(canvas.get('height')) // SCALE
    rect(0,h-86,1000,86,CLOUD)
    label(40,h-58,note,19,INK,True)
    label(40,h-24,'Film Atlas    /    Apple M6 · 32 GB    /    MacBench Lite    /    © 2026 MaverickHQ · CC BY 4.0 · Logo reserved',16,MUTED)
    ET.ElementTree(canvas).write(output/(name+'.svg'), encoding='utf-8', xml_declaration=True)


def matrix(rows):
    start(1,'Task outcomes','One model delivered all three repairs',
          'Glimmer passed with every client. Two clients also returned a review.',926)
    for x, name, sub in [(40,'Model',''),(190,'Client',''),(455,'Tools','3 min'),(650,'Review','10 min'),(856,'Repair','20 min')]:
        anchor='lm' if x<350 else 'mm'
        label(x,222,name,23,INK,True,anchor)
        label(x,251,sub,18,MUTED,False,anchor)
    names={'repetition':'Repetition','context_limit':'Context limit','infrastructure':'Infrastructure'}
    lookup={(r[2],r[0],r[3]):r for r in rows}
    for i,m in enumerate(MODELS):
        y0=299+190*i
        rect(40,y0-31,920,1,LINE)
        if m=='glimmer':
            rect(28,y0-26,938,166,'#effbf7',9)
            rect(28,y0-26,6,166,TEAL)
        label(46,y0,MODELS[m],25,INK,True)
        for j,c in enumerate(CLIENTS):
            y=y0+j*57
            label(190,y,CLIENTS[c],22,INK)
            for x,task in zip((455,650,856),('L1','L2','L3')):
                r=lookup[m,c,task]
                state=r[4]
                if state=='accepted':
                    bg,fg=('#d9f6ec',TEAL) if task=='L1' else (TEAL,WHITE)
                    rect(x-91,y-23,182,46,bg,7)
                    polygon([(x-64,y),(x-59,y-5),(x-52,y+2),(x-39,y-12),(x-34,y-7),(x-52,y+12)],fg)
                    label(x+14,y,'Pass',23,fg,True,'mm')
                elif state=='scored':
                    rect(x-91,y-23,182,46,BLUE,7)
                    label(x,y,f'{r[6]} / 10',24,WHITE,True,'mm')
                elif state=='blocked':
                    label(x,y,'Not started',20,MUTED,False,'mm')
                else:
                    rect(x-91,y-23,182,46,'#fff0e4',7)
                    label(x,y,names.get(state,state.title()),20,RUST,True,'mm')
    save('01-outcomes','GLM timed out with OpenCode on the tool check. Its review and repair never started.')


def radar(cx, cy, values, colour):
    # Each spoke has the same display range across clients. No composite score.
    import math
    axes = [('Requests', 20, 0, -139), ('Tool calls', 25, 105, -83),
            ('Output', 5000, 77, 111), ('Uncached', 30000, -77, 111),
            ('Peak uncached', 8000, -96, -83)]

    def vertex(i, share):
        angle = i * 2 * math.pi / len(axes)
        return cx + 100*share*math.sin(angle), cy - 100*share*math.cos(angle)

    for level in (1, .5):
        polygon([vertex(i, level) for i in range(5)], CLOUD if level==1 else WHITE, LINE, 2)
    for i in range(5):
        x, y = vertex(i, 1)
        ET.SubElement(canvas, 'line', x1=str(cx), y1=str(cy), x2=str(x), y2=str(y), stroke='#aebed0')
    points = []
    for i, (name, limit, dx, dy) in enumerate(axes):
        if not 0 <= values[i] <= limit:
            raise ValueError(f'Check {name} display range')
        points.append(vertex(i, values[i]/limit))
        label(cx+dx, cy+dy-13, name, 18, MUTED, True, 'mm')
        label(cx+dx, cy+dy+11, f'{values[i]:,}', 22, INK, True, 'mm')
    polygon(points, colour, colour, 4, .20)
    for x, y in points:
        dot(x, y, 7, WHITE)
        dot(x, y, 5, colour)


def analysis(rows):
    import csv
    with (HERE/'extension.csv').open() as file:
        logs = {(r['model'], r['client']): r for r in csv.DictReader(file)
                if r['slot']=='L2' and r['outcome']=='scored'}
    graded = sorted((r for r in rows if r[4]=='scored'), key=lambda r: -int(r[6]))
    start(2, 'Review workload', 'How much input came from cache?',
          'Three completed reviews   /   Counts include every request in the session.', 1090)
    totals = []
    for i, r in enumerate(graded):
        cx = 180+i*320
        model, client = r[2], r[0]
        log = logs[model, client]
        requests = int(log['requests'])
        total, cached = int(log['cache_input']), int(log['cached_tokens'])
        if int(log['cache_samples']) != requests or not 0 <= cached <= total or not total:
            raise ValueError('Incomplete cache accounting')
        fresh = total - cached
        totals.append((MODELS[model], CLIENTS[client], total, fresh))
        if i:
            rect(cx-160, 211, 1, 406, LINE)
        label(cx, 230, MODELS[model], 28, INK, True, 'mm')
        label(cx, 264, CLIENTS[client], 23, MUTED, False, 'mm')
        radar(cx, 460, [requests, int(log['tools']), int(log['output_tokens']),
                        fresh, int(log['max_uncached_input'])], [BLUE, TEAL, '#9b491b'][i])
    label(500, 641, 'Chart scales   /   20 requests   ·   25 tool calls   ·   5,000 output tokens', 20, MUTED, False, 'mm')
    label(500, 673, '30,000 uncached input tokens per session   ·   8,000 per request', 20, MUTED, False, 'mm')
    rect(40, 704, 920, 1, LINE)
    label(40, 745, 'INPUT TOKEN REUSE', 20, INK, True)
    for x, colour, name in [(366, TEAL, 'Cached'), (542, '#e4eaf3', 'Uncached')]:
        rect(x, 735, 20, 20, colour, 4)
        label(x+30, 745, name, 20, MUTED)
    label(958, 745, 'TOTAL INPUT', 18, MUTED, True, 'rm')
    for i, (model, client, total, fresh) in enumerate(totals):
        y = 803+i*72
        share = (total-fresh)/total
        label(40, y, model+' / '+client, 22, INK, True)
        rect(343, y-23, 445, 46, '#e4eaf3', 5)
        rect(343, y-23, 445*share, 46, TEAL, 5)
        label(360, y, f'{share:.1%} cached', 22, WHITE, True)
        label(958, y, f'{total:,}', 25, INK, True, 'rm')
    save('02-analysis', 'Uncached is the session total. Peak uncached is the largest amount in a single request.')


def repairs(rows):
    start(3,'Repair latency','Claude Code delivered the fastest fix',
          'With Glimmer, all three patches passed the same 1,014 checks on one defect.',842)
    label(40,226,'TIME TO ACCEPTED PATCH',18,MUTED,True)
    label(955,226,'GAP TO FASTEST',18,MUTED,True,'rm')
    passed=sorted((r for r in rows if r[3]=='L3' and r[4]=='accepted'),key=lambda r:float(r[5]))
    for seconds in range(0,501,100):
        x=231+seconds*1.14
        rect(x,266,1,233,LINE)
        label(x,522,f'{seconds} s',18,MUTED,False,'mm')
    for i,r in enumerate(passed):
        y=301+78*i
        seconds=float(r[5])
        label(40,y,CLIENTS[r[0]],24,INK,True)
        w=seconds*1.14
        rect(231,y-23,w,46,TEAL if not i else '#395582',5)
        label(231+w-13,y,f'{seconds:.2f} s',23,WHITE,True,'rm')
        gap=seconds-float(passed[0][5])
        label(955,y,f'+{gap:.2f} s' if i else 'Fastest',21,TEAL if not i else INK,True,'rm')
    rect(40,567,920,159,CLOUD,10)
    label(64,601,'PLAYBACK RULE',18,MUTED,True)
    for x,title,caption,pos in [(65,'Play','Return to release',0),(530,'Resume','Continue from pause',.65)]:
        label(x,647,title,24,INK,True)
        label(x+120,647,caption,20,MUTED)
        rect(x,688,380,4,'#a1b2c8')
        dot(x+380*pos,690,10,TEAL)
        polygon([(x+376,680),(x+391,690),(x+376,700)],INK)
    save('03-repair','Three of eight attempts passed within 20 minutes. Timeline positions are illustrative.')


def dashboard(rows):
    start(4,'Study summary','The best result depends on the task',
          'Glimmer with Codex led on review score. Claude Code was fastest on repair.',810)
    started=[r for r in rows if r[4]!='blocked']
    counts=[('Starts',len(started),len(rows))]
    for task,name,status in [('L1','Qualified','accepted'),('L2','Reviews graded','scored'),('L3','Repairs passed','accepted')]:
        group=[r for r in started if r[3]==task]
        counts.append((name,sum(r[4]==status for r in group),len(group)))
    for i,(name,n,total) in enumerate(counts):
        x=40+234*i
        label(x,234,name,22,MUTED,True)
        label(x,290,f'{n} / {total}',40,INK,True)
        rect(x,331,210,10,LINE,5)
        rect(x,331,210*n/total,10,BLUE if i==2 else TEAL,5)
    for x,title in [(40,'GLIMMER'),(252,'REVIEW SCORE'),(624,'REPAIR TIME')]:
        label(x,402,title,19,MUTED,True)
    pairs={c:{r[3]:r for r in rows if r[0]==c and r[2]=='glimmer'} for c in CLIENTS}
    for i,c in enumerate(('codex','opencode','claude')):
        y=467+i*87
        rect(40,y-43,920,1,LINE)
        label(40,y,CLIENTS[c],24,INK,True)
        a,b=pairs[c]['L2'],pairs[c]['L3']
        if a[4]=='scored':
            for j in range(10):
                rect(252+23*j,y-14,19,28,BLUE if j<int(a[6]) else LINE,3)
            label(494,y,f'{a[6]}/10',24,BLUE,True)
        else:
            label(252,y,'Timeout',23,RUST,True)
        rect(624,y-13,float(b[5])*.46,26,TEAL,4)
        label(955,y,f'{float(b[5]):.2f} s',23,TEAL,True,'rm')
    label(252,694,'Higher score is better',19,MUTED)
    label(624,694,'Shorter time is better',19,MUTED)
    save('04-summary','One project, one attempt per started task. Two blocked tasks are excluded from starts.')



def time_budget(rows):
    from measures import elapsed
    data = list(elapsed(rows))
    share = sum(r[4] for r in data) / sum(r[2] for r in data)
    start(5, 'Delivery', f'{share:.1%} of time went to unsuccessful runs',
          'Elapsed minutes across 16 starts   /   Qualification and blocked tasks excluded', 694)
    for x, colour, name in [(40,TEAL,'Graded review or accepted fix'),(536,'#aa431c','No submission or no accepted fix')]:
        rect(x,227,22,22,colour,4)
        label(x+33,238,name,22,INK,True)
    for i, (slot,count,total,done,other) in enumerate(data):
        y=311+i*151
        label(40,y,('Project review' if slot=='L2' else 'Playback repair')+f'    /    {count} starts',24,INK,True)
        label(958,y,f'{total/60:.1f} min total',23,MUTED,True,'rm')
        x=40
        for duration,colour in [(done,TEAL),(other,'#aa431c')]:
            width=18*float(duration)/60
            rect(x,y+32,width,58,colour,3)
            label(x+width/2,y+61,f'{duration/60:.1f} min',25,WHITE,True,'mm')
            x+=width
    save('05-delivery','Times include stop overhead. The experiment did not measure developer labour or cost.')


def context(rows):
    from measures import direct
    import baseline
    start(6, 'Direct recall','32K recall took 156 s cold and 39 s warm',
          'Glimmer   /   Median seconds for three passes per condition   /   No coding client',730)
    for x,colour,title in [(40,BLUE,'Cold · no cached input'),(496,TEAL,'Warm · reused prefix')]:
        rect(x,227,22,22,colour,4)
        label(x+36,238,title,22,INK,True)
    for tick in (0,30,60,90,120,150,180):
        x=170+4.1*tick
        rect(x,283,1,276,LINE)
        label(x,580,f'{tick} s',19,MUTED,False,'mm')
    for i,(positions,cold,warm) in enumerate(direct(baseline.derive()['direct_b'])):
        y=322+i*96
        label(40,y,f'{positions//1024}K',27,INK,True)
        for val,dy,colour in ((cold,-17,BLUE),(warm,17,TEAL)):
            rect(170,y+dy-12,4.1*val,24,colour,3)
            label(182+4.1*val,y+dy,f'{val:.1f}',21,INK,True)
    label(40,620,'Deadline 180 s per request   /   64K was never started',20,MUTED)
    save('06-recall','The warm request also changed the question. These times cannot isolate cache effects.')

if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path,default=Path('.local/figures'))
    output=parser.parse_args().out
    data=published.verify()
    output.mkdir(parents=True,exist_ok=True)
    for draw in (matrix,analysis,repairs,dashboard,time_budget,context):
        draw(data)
