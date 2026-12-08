#!/usr/bin/env python3
"""Build original, self-contained animated SVGs from public GitHub profile data."""
import os, json, io, re, math
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.request import Request, urlopen
from html import escape
from html.parser import HTMLParser
from PIL import Image, ImageOps

USER = "alilotfi23"
OUT = Path("assets")
OUT.mkdir(exist_ok=True)
TOKEN = os.getenv("GITHUB_TOKEN", "")
TODAY = datetime.now(timezone.utc).date() - timedelta(days=1)
START = TODAY - timedelta(days=364)

def fetch(url, payload=None, auth=False):
    headers = {"User-Agent": "profile-insights", "Accept": "application/vnd.github+json"}
    if payload is not None:
        headers["Content-Type"] = "application/json"
    if auth and TOKEN:
        headers["Authorization"] = "Bearer " + TOKEN
    with urlopen(Request(url, data=json.dumps(payload).encode() if payload is not None else None, headers=headers), timeout=45) as r:
        return r.read()

def api(path):
    return json.loads(fetch("https://api.github.com" + path, auth=True))

class CalendarParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.cells, self.tips, self.active = {}, {}, None
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if a.get("data-date") and a.get("id"):
            self.cells[a["id"]] = a["data-date"]
        if tag == "tool-tip" and a.get("for"):
            self.active = a["for"]
            self.tips[self.active] = ""
    def handle_data(self, data):
        if self.active:
            self.tips[self.active] += data
    def handle_endtag(self, tag):
        if tag == "tool-tip":
            self.active = None

def calendar():
    # Prefer the same anonymous public calendar visitors see.
    try:
        p = CalendarParser()
        p.feed(fetch(f"https://github.com/users/{USER}/contributions?from={START}&to={TODAY}").decode())
        values = {}
        for ident, day in p.cells.items():
            label = p.tips.get(ident, "")
            m = re.search(r"([\d,]+)\s+contributions?", label, re.I)
            if m:
                values[day] = int(m.group(1).replace(",", ""))
            elif re.search(r"no contributions?", label, re.I):
                values[day] = 0
        if all((START+timedelta(days=i)).isoformat() in values for i in range(365)):
            return values
    except Exception as e:
        print("Public calendar parser:", type(e).__name__)
    query = """query($login:String!, $from:DateTime!, $to:DateTime!) {
      user(login:$login) { contributionsCollection(from:$from,to:$to) {
        contributionCalendar { weeks { contributionDays { date contributionCount } } }
      } } }"""
    data = json.loads(fetch("https://api.github.com/graphql", {
        "query": query, "variables": {"login": USER, "from": (START-timedelta(days=1)).isoformat()+"T00:00:00Z",
                                       "to": (TODAY+timedelta(days=1)).isoformat()+"T00:00:00Z"}}, auth=True))
    weeks = data["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
    values = {d["date"]: d["contributionCount"] for w in weeks for d in w["contributionDays"]}
    needed = {(START+timedelta(days=i)).isoformat() for i in range(365)}
    if not needed.issubset(values):
        print("GraphQL calendar dates:", len(values), min(values, default="none"), max(values, default="none"))
        try:
            public = json.loads(fetch(f"https://github-contributions-api.jogruber.de/v4/{USER}?y=last"))
            values.update({d["date"]: int(d["count"]) for d in public["contributions"]})
        except Exception as e:
            print("Public calendar fallback:", type(e).__name__)
    if not needed.issubset(values):
        raise RuntimeError(f"Missing {len(needed-values.keys())} public calendar dates")
    return values

def save(name, width, height, body, title, css=""):
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img"><title>{escape(title)}</title><style>{css}</style>{body}</svg>'
    (OUT / name).write_text(svg, encoding="utf-8")

def text(x,y,s,size=14,color="#cbd5e1",weight="400",family="monospace"):
    return f'<text x="{x}" y="{y}" fill="{color}" font-family="{family}" font-size="{size}" font-weight="{weight}">{escape(str(s))}</text>'

def frame(w,h,accent="#30455b"):
    return f'<rect x="1" y="1" width="{w-2}" height="{h-2}" rx="15" fill="#0b1220" stroke="{accent}"/>'

def level(v):
    return 0 if not v else 1 if v<3 else 2 if v<6 else 3 if v<12 else 4

def points(coords):
    return " ".join(f"{x:.2f},{y:.2f}" for x,y in coords)

def polygon(coords,fill,extra=""):
    return f'<polygon points="{points(coords)}" fill="{fill}" {extra}/>'

def build(values, profile, repos, avatar):
    days = [(START+timedelta(days=i), values.get((START+timedelta(days=i)).isoformat(),0)) for i in range(365)]
    if sum(d.isoformat() in values for d,_ in days) < 365:
        raise RuntimeError("Calendar incomplete; refusing to publish misleading data")
    base = START - timedelta(days=(START.weekday()+1)%7)
    grid = [((d-base).days//7,(d-base).days%7,v) for d,v in days]
    counts=[v for _,v in days]
    total=sum(counts); active=sum(v>0 for v in counts); peak=max(counts)
    best=run=0
    for v in counts:
        run=run+1 if v else 0
        best=max(run,best)
    current=0
    for v in reversed(counts[:-1] if not counts[-1] else counts):
        if not v: break
        current+=1

    # Space shooter: real contribution cells, a moving ship and laser pulses.
    palette=["#172c34","#124c43","#137e6e","#20ad95","#69ead0"]
    w,h=1000,285
    b=[frame(w,h),text(26,29,"CONTRIBUTION ARCADE  /  SPACE PATROL",12,"#60a5fa","700"),text(26,48,"365 DAYS  •  "+f"{total:,}"+" CONTRIBUTIONS",11,"#94a3b8")]
    for col,row,v in grid:
        x=25+col*17.9; y=66+row*18
        attr=f'class="target" style="animation-delay:{col*0.1846-0.72:.2f}s"' if v else ""
        b.append(f'<rect x="{x:.2f}" y="{y}" width="14" height="14" rx="3" fill="{palette[level(v)]}" {attr}/>')
        if v>=12:
            b.append(f'<circle cx="{x+7:.2f}" cy="{y+7}" r="2" fill="#c1fff1"/>')
    for i in range(20):
        x=25+(i*137)%950;y=205+(i*19)%53
        b.append(f'<circle cx="{x}" cy="{y}" r="1.2" fill="#334155"/>')
    b.append('<g transform="translate(35 235)"><g class="ship"><g class="laser" fill="#7cf9d4"><rect x="-1.5" y="-22" width="3" height="12" rx="1"/><circle cy="-36" r="2.5"/><circle cy="-50" r="2"/></g><path d="M0 -21L-10 10L0 5L10 10Z" fill="#60a5fa" stroke="#93c5fd"/><path d="M0 -12L-3 1H3Z" fill="#e0f2fe"/><path class="flame" d="M-4 9L0 20L4 9Z" fill="#fb923c"/></g></g>')
    b.append(text(26,270,"AUTO-PLAY  /  NO INPUT REQUIRED",10,"#64748b"))
    css=""" .ship{animation:patrol 12s linear infinite}.laser{animation:fire .42s linear infinite}.flame{animation:flicker .22s alternate infinite}.target{animation:hit 12s infinite}@keyframes patrol{0%{transform:translateX(0px)}80%{transform:translateX(925px)}100%{transform:translateX(0px)}}@keyframes fire{0%{transform:translateY(0);opacity:1}100%{transform:translateY(-28px);opacity:0}}@keyframes flicker{to{opacity:.35}}@keyframes hit{0%,12%,100%{opacity:1}6%{opacity:.22}}@media(prefers-reduced-motion:reduce){.ship,.laser,.flame,.target{animation:none}}"""
    save("contribution-arcade.svg",w,h,"".join(b),"Animated contribution space patrol",css)

    # Isometric buildings: every day is a building, height encodes contribution count.
    w,h=1000,420
    b=[frame(w,h,"#1e766e"),text(28,38,"CONTRIBUTION CITY",14,"#2dd4bf","700"),text(28,84,f"{total:,}",39,"#ccfbf1","700"),text(28,105,"contributions / last 365 days",12,"#94a3b8"),text(28,135,f"ACTIVE DAYS  {active}",12,"#5eead4"),text(28,155,f"BUSIEST DAY  {peak}",12,"#5eead4")]
    # Back-to-front painter order; square top with fixed 3D projection.
    for col,row,v in sorted(grid,key=lambda item:(item[0]+item[1],item[0])):
        x=310+col*11.3-row*11.3; y=155+col*3.8+row*3.8
        height=4+v*1.35 if peak<=75 else 4+v*(101/max(1,peak))
        ytop=y-height
        top=["#163f45","#1c786e","#23a493","#3fc3b0","#80e8d5"][level(v)]
        left=["#102c35","#13544f","#187367","#219589","#4eb4a7"][level(v)]
        right=["#0f242d","#10433f","#135d55","#19786e","#319d90"][level(v)]
        p0=(x,ytop);p1=(x+11.1,ytop+3.7);p2=(x,ytop+7.4);p3=(x-11.1,ytop+3.7)
        b.append(polygon([p3,p2,(p2[0],p2[1]+height),(p3[0],p3[1]+height)],left))
        b.append(polygon([p2,p1,(p1[0],p1[1]+height),(p2[0],p2[1]+height)],right))
        b.append(polygon([p0,p1,p2,p3],top,'stroke="#0b1220" stroke-width=".35"'))
        if v and v==peak:
            b.append(f'<circle class="beacon" cx="{x}" cy="{ytop-3}" r="2.5" fill="#a7fff2"/>')
    b.extend([text(28,385,"ONE BUILDING = ONE DAY  /  HEIGHT = ACTIVITY",11,"#94a3b8"),text(28,402,f"@{USER}  •  {TODAY.isoformat()} UTC",10,"#64748b")])
    save("contribution-city.svg",w,h,"".join(b),"Isometric contribution city",'.beacon{animation:pulse 2s ease-in-out infinite}@keyframes pulse{50%{opacity:.15}}@media(prefers-reduced-motion:reduce){.beacon{animation:none}}')

    # Terminal: public avatar converted into a true pixel mosaic (no external image refs).
    w,h=1000,375
    b=[frame(w,h,"#315d88")]
    for i,c in enumerate(["#f87171","#fbbf24","#2dd4bf"]):
        b.append(f'<circle cx="{23+i*15}" cy="22" r="4" fill="{c}"/>')
    b.append(text(79,26,f"{USER}@github:~$ neofetch --live",13,"#60a5fa","700"))
    b.append('<rect x="29" y="61" width="278" height="278" rx="9" fill="#111e30" stroke="#24364a"/>')
    pixel=ImageOps.fit(avatar.convert("RGB"),(34,34),method=Image.Resampling.LANCZOS)
    for yy in range(34):
        for xx in range(34):
            r,g,bl=pixel.getpixel((xx,yy))
            b.append(f'<rect x="{32+xx*8}" y="{64+yy*8}" width="8" height="8" fill="#{r:02x}{g:02x}{bl:02x}"/>')
    langs={}
    for repo in repos:
        lang=repo.get("language")
        if lang: langs[lang]=langs.get(lang,0)+1
    language=", ".join(sorted(langs,key=lambda k:(-langs[k],k))[:4]) or "—"
    created=date.fromisoformat(profile["created_at"][:10])
    months=(TODAY.year-created.year)*12+TODAY.month-created.month-(TODAY.day<created.day)
    rows=[("Name",profile.get("name") or USER),("Role","DevOps & Cloud Engineer"),("Uptime",f"{months//12} years, {months%12} months on GitHub"),("Languages",language),("Public repos",str(profile["public_repos"])),("Stars",f'{sum(r["stargazers_count"] for r in repos):,}'),("Followers / following",f'{profile["followers"]} / {profile["following"]}'),("Contributions / active days",f"{total:,} / {active}"),("Streak / best (365d)",f"{current}d / {best}d")]
    b.append(text(333,66,"SYSTEM IDENTITY  ─────────────────────────────────",13,"#2dd4bf","700"))
    for i,(label,value) in enumerate(rows):
        y=94+i*25
        b.append(text(333,y,label,13,"#60a5fa"))
        b.append(text(565,y,str(value)[:50],13,"#e2e8f0"))
    b.append(text(333,326,f"{USER}@github:~$",13,"#2dd4bf","700"))
    b.append('<rect class="cursor" x="501" y="314" width="8" height="15" fill="#60a5fa"/>')
    b.append(text(333,350,"PUBLIC PROFILE  /  "+TODAY.isoformat()+" UTC",10,"#64748b"))
    save("neofetch-profile.svg",w,h,"".join(b),"Pixel avatar and GitHub terminal profile",'.cursor{animation:blink 1s steps(1) infinite}@keyframes blink{50%{opacity:0}}@media(prefers-reduced-motion:reduce){.cursor{animation:none}}')

if __name__ == "__main__":
    profile=api(f"/users/{USER}")
    repos=[]
    for page in range(1,21):
        batch=api(f"/users/{USER}/repos?type=owner&per_page=100&page={page}")
        repos.extend(r for r in batch if not r.get("private"))
        if len(batch)<100: break
    avatar=Image.open(io.BytesIO(fetch(profile["avatar_url"])))
    build(calendar(),profile,repos,avatar)
