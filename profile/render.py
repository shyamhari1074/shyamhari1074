"""Run with Python 3.10+ from any directory. No packages required.
Use --refresh to fetch fresh GitHub data, otherwise redraw from snapshot.json.
"""
from collections import Counter
from datetime import date, timedelta
from html import escape as esc
from html.parser import HTMLParser
from math import sin,cos,pi
from pathlib import Path
from urllib.request import Request,urlopen
import json,os,re,sys

base=Path(__file__).resolve().parent
config=json.loads((base/'config.json').read_text())
user=config['username']
assert re.fullmatch('[a-zA-Z0-9-]+',user)
snap=base/'snapshot.json'
cards=base/'cards'
cards.mkdir(exist_ok=True)

def fetch(url,query=None):
    headers={'User-Agent':'github-profile-renderer'}
    if url.startswith('https://api.github.com/') and os.getenv('PROFILE_TOKEN'):
        headers['Authorization']='Bearer '+os.environ['PROFILE_TOKEN']
    data=None if not query else json.dumps({'query':query,'variables':{'login':user}}).encode()
    with urlopen(Request(url,headers=headers,data=data),timeout=40) as response:
        return response.read().decode()

class Calendar(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids={}
        self.days={}
        self.key=None
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag=='td' and 'data-date' in a: self.ids[a['id']]=a['data-date']
        if tag=='tool-tip': self.key=self.ids.get(a.get('for'))
    def handle_endtag(self,tag):
        if tag=='tool-tip': self.key=None
    def handle_data(self,data):
        if self.key:
            m=re.match(r'(No|[0-9,]+) contributions? on',data.strip())
            if m: self.days[self.key]=int(m[1].replace('No','0').replace(',',''))

def activity():
    if os.getenv('PROFILE_TOKEN'):
        q='''query($login: String!) {
          user(login:$login) { contributionsCollection { contributionCalendar {
          weeks { contributionDays { date contributionCount } } } } } }'''
        result=json.loads(fetch('https://api.github.com/graphql',q))
        weeks=result['data']['user']['contributionsCollection']['contributionCalendar']['weeks']
        return {d['date']:d['contributionCount'] for w in weeks for d in w['contributionDays']}
    parser=Calendar()
    parser.feed(fetch(f'https://github.com/users/{user}/contributions'))
    return parser.days

def refresh():
    api=f'https://api.github.com/users/{user}'
    person=json.loads(fetch(api))
    repos=[]
    page=1
    while True:
        batch=json.loads(fetch(api+'/repos'+(f'?page={page}' if page>1 else '')))
        repos+=batch
        if len(batch)<30: break
        page+=1
    own=[r for r in repos if not r['fork']]
    counts=Counter(r['language'] for r in own if r['language'])
    days=activity()
    end=date.fromisoformat(max(days))
    ordered=[days[(end-timedelta(days=n)).isoformat()] for n in reversed(range(365))]
    return dict(username=user,followers=person['followers'],repositories=len(repos),
                stars=sum(r['stargazers_count'] for r in own),joined=person['created_at'][:4],
                languages=dict(sorted(counts.items(),key=lambda pair:(-pair[1],pair[0]))),
                through=str(end),days=ordered)

if '--refresh' in sys.argv:
    data=refresh()
    snap.write_text(json.dumps(data,indent=2)+'\n')
else:
    data=json.loads(snap.read_text())
assert data['username']==user
days=data['days']
end=date.fromisoformat(data['through'])
start=end-timedelta(days=len(days)-1)
best=run=0
for d in days:
    run=run+1 if d else 0
    best=max(best,run)
langs=list(data['languages'].items())
if len(langs)>5: langs=langs[:4]+[('Other',sum(v for k,v in langs[4:]))]
ink='#10110e'
lime='#e4fa00'
paper='#f6f6ed'

def rect(x,y,w,h,c,r=0):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{c}" rx="{r}"/>'
def txt(x,y,s,size=24,c=None,weight=400,mono=False,anchor='start',ls=0):
    font='Menlo,Consolas,monospace' if mono else 'Arial,Helvetica,sans-serif'
    return f'<text x="{x}" y="{y}" text-anchor="{anchor}" font-family="{font}" font-size="{size}" font-weight="{weight}" letter-spacing="{ls}" fill="{c or fg}">{esc(str(s))}</text>'
def line(x,y,x2,y2,c,w=1):
    return f'<path d="M{x} {y}L{x2} {y2}" stroke="{c}" stroke-width="{w}"/>'
def star(x,y,r,c):
    return ''.join(f'<path transform="rotate({a} {x} {y})" stroke="{c}" stroke-width="{r*.28}" d="M{x-r} {y}h{2*r}"/>' for a in range(0,180,45))
def save(name,w,h,body,title):
    svg=f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}"><title>{esc(title)}</title>'+rect(0,0,w,h,bg)+body+'</svg>'
    (cards/(name+'-'+theme+'.svg')).write_text(svg+'\n')
def heading(name,num,w=960):
    return (rect(32,26,44,31,lime)+txt(54,49,num,21,ink,700,True,'middle')+
            txt(90,50,name,26,fg,700,True,ls=1)+star(w-46,41,14,accent)+line(32,75,w-32,75,rule,1.5))

# A trefoil traced by a series of short, shaded rings.
def knot():
    rings=[]
    for i in range(168):
        a=i*2*pi/168
        x=782+46*(sin(a)+2*sin(2*a))
        y=140+34*(cos(a)-2*cos(2*a))
        z=-sin(3*a)
        rings.append((z,f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{25+z*5:.1f}" fill="{bg}" stroke="{accent}" stroke-width="1.6" style="animation-delay:{-i*6/168:.3f}s"/>'))
    css='''<style>@media (prefers-reduced-motion:no-preference){circle{animation:trace 6s linear infinite}@keyframes trace{0%,86%,100%{stroke-width:1.6}93%{stroke-width:4.4}}}</style>'''
    return css+''.join(r for _,r in sorted(rings))
def draw():
    s=star(48,42,17,accent)+txt(82,50,'@'+user,23,accent,700,True)
    s+=txt(30,112,config['headline'],51,fg,700,ls=-2)
    for i,row in enumerate(config['intro']): s+=txt(32,158+i*33,row,26)
    save('intro',960,260,s+knot(),config['headline'])
    s=heading('TOOLKIT','01')
    paths=['M2 8l-8 7 8 7 M16 8l8 7-8 7 M12 3L6 27','M-4 26V15H2V26Z M6 26V4H12V26Z M16 26V10H22V26Z','M-3 5L21 15 -3 25Z M-3 5L9 15 -3 25 M9 15H21','M-4 25V4 M-4 25H23 M0 18L7 11 12 15 22 4','M-2 4H22V26H-2Z M3 10L8 15 3 20 M11 20H17']
    for i,(label,values) in enumerate(config['toolkit']):
        y=119+56*i
        if i: s+=line(32,y-36,928,y-36,rule)
        s+=f'<path d="{paths[i]}" transform="translate(40 {y-24})" stroke="{accent}" stroke-width="2.6" fill="none"/>'
        s+=txt(89,y,label,25,fg,700)+txt(259,y,values,25)
    save('stack',960,375,s,'Toolkit')
    s=heading('GITHUB','02',470)
    s+=line(235,96,235,319,rule)+line(32,208,438,208,rule)
    for i,(key,label) in enumerate([('repositories','Public repos'),('followers','Followers'),('stars','Stars earned'),('joined','Joined')]):
        x=32+221*(i%2)
        y=152+118*(i//2)
        s+=txt(x,y,data[key],55,accent,700,ls=-2)+txt(x,y+32,label,23,fg)
    save('stats',470,344,s,'GitHub profile')
    s=heading('LANGUAGES','03',470)
    s+=txt(32,110,'Primary language by repo',23,muted)
    for i,(label,n) in enumerate(langs):
        y=148+42*i
        s+=txt(32,y,label,22,fg,700)+rect(246,y-15,140,13,rule)+rect(246,y-15,round(140*n/max(v for _,v in langs)),13,accent)+txt(438,y,n,23,fg,700,True,'end')
    save('languages',470,344,s,'Primary languages of public non-fork repositories with detected languages')
    s=heading('CONTRIBUTIONS','04')
    s+=txt(878,50,f'{start:%d %b %Y} – {end:%d %b %Y}',21,muted,400,True,'end')
    for i,(n,label) in enumerate([(sum(bool(d) for d in days),'Active days'),(max(days),'Most in one day'),(best,'Best streak in days')]):
        x=32+304*i
        s+=txt(x,145,n,56,accent,700,ls=-2)+txt(x,179,label,25)
    colors=[rule,'#545e22','#889721','#bfce23',lime] if theme=='dark' else [rule,'#bbc946','#889715','#556200','#283100']
    offset=(start.weekday()+1)%7
    for j,d in enumerate(days):
        w,r=divmod(j+offset,7)
        s+=rect(32+w*17,207+r*17,14,14,colors[min(d,4)],2)
    s+=txt(32,365,'SUN – SAT',18,muted,700,True)+txt(662,365,'Less',19,muted)
    for j,c in enumerate(colors): s+=rect(718+j*21,351,16,16,c,2)
    s+=txt(838,365,'4+ / day',19,muted)
    save('activity',960,390,s,'GitHub contribution calendar')
    for name,label in [('linkedin','LinkedIn'),('email','Email'),('github','GitHub')]:
        s=rect(0,0,308,76,lime)+txt(24,49,label,31,ink,700,ls=-1)
        s+='<path d="M258 50l24-24m-23 0h23v23" stroke="#10110e" stroke-width="4" fill="none"/>'
        save(name,308,76,s,label)

for theme in ['dark','light']:
    bg,fg,accent,rule,muted=(('#141510',paper,lime,'#33352c','#bfc2b3') if theme=='dark' else (paper,ink,'#536000','#dcdfcd','#494d42'))
    draw()

def pic(name,alt,width=100):
    path='profile/cards/'+name
    return f'<picture><source media="(prefers-color-scheme: dark)" srcset="{path}-dark.svg"><img src="{path}-light.svg" width="{width}%" alt="{esc(alt)}"></picture>'

stack='. '.join(f'{a}: {b}' for a,b in config['toolkit'])
stats='{repositories} public repos, {followers} followers, {stars} stars on non-forks. Joined {joined}.'.format(**data)
languages='Primary language of public non-forks with a detected language. '+', '.join(f'{k}: {n}' for k,n in langs)
activity_alt=f'{start} to {end}. {sum(bool(d) for d in days)} active days. Peak: {max(days)} contributions in a day. Longest streak in this period: {best} days.'
links=[('linkedin','LinkedIn',config['linkedin']),('email','Email Shyam','mailto:'+config['email']),('github','GitHub','https://github.com/'+user)]
buttons=' '.join(f'<a href="{esc(url)}">{pic(name,label,32)}</a>' for name,label,url in links)
content=[
'<!-- Generated by profile/render.py from profile/config.json and profile/snapshot.json. -->',
'<div align="center">',
'<img src="banner.png" width="100%" alt="Shyam Hari — AI and Data Science">',
pic('intro',config['headline']+'. '+' '.join(config['intro'])),
buttons,
pic('stack',stack),
pic('stats',stats,49)+' '+pic('languages',languages,49),
pic('activity',activity_alt),
'</div>',
'''<details>
<summary><strong>One quick data puzzle · Which plot has the strongest linear correlation?</strong></summary>

![A shows a roughly linear trend, B a curve, C a line with one outlier and D a vertical cluster with one distant point.](profile/cards/quartet.svg)

<details>
<summary>Reveal the answer</summary>

**It’s a four-way tie.** Each plot has a Pearson correlation of **0.82** to two decimal places. Even the fitted lines are practically identical.

Cover the far-right point in **D**. Every remaining point has the same x-value, so the correlation becomes undefined. That’s why I like to plot the data first.

[Read about Anscombe’s quartet](https://en.wikipedia.org/wiki/Anscombe%27s_quartet)

</details>
</details>''']
(base.parent/'README.md').write_text('\n\n'.join(content)+'\n')
