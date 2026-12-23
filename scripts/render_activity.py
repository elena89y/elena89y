"""Render the GitHub-visible contribution calendar; never request repository details."""
from datetime import date, timedelta
from html import escape
import json
import os
from pathlib import Path
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"
QUERY = """query($login: String!) {
  user(login: $login) {
    contributionsCollection {
      contributionCalendar {
        weeks { contributionDays { date contributionCount } }
      }
    }
  }
}"""
PALETTE = ["#eee8f5", "#d6c1ec", "#b18ad9", "#9860cd", "#7242a8"]

def fetch_days():
    token = os.environ["GITHUB_TOKEN"]
    body = json.dumps({"query": QUERY, "variables": {"login": "elena89y"}}).encode()
    request = urllib.request.Request("https://api.github.com/graphql", data=body,
        headers={"Authorization": "Bearer " + token, "Content-Type": "application/json",
                 "User-Agent": "elena89y-public-profile-activity"})
    with urllib.request.urlopen(request, timeout=30) as response:
        payload = json.load(response)
    if payload.get("errors"):
        raise RuntimeError("GitHub contribution query failed; previous cards retained")
    weeks = payload["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
    items = {date.fromisoformat(d["date"]): int(d["contributionCount"])
             for week in weeks for d in week["contributionDays"]}
    if not items or min(items.values()) < 0:
        raise ValueError("Unexpected calendar response")
    return items

def shell(title, desc, inner, height):
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="850" height="{height}" viewBox="0 0 850 {height}" role="img" aria-labelledby="title desc">
<title id="title">{escape(title)}</title><desc id="desc">{escape(desc)}</desc>
<defs><linearGradient id="accent"><stop stop-color="#8c5bc2"/><stop offset="1" stop-color="#de88bb"/></linearGradient><linearGradient id="area" x1="0" x2="0" y1="0" y2="1" gradientUnits="objectBoundingBox"><stop stop-color="#b38bdc" stop-opacity=".27"/><stop offset="1" stop-color="#b38bdc" stop-opacity=".025"/></linearGradient></defs>
<rect x="1" y="1" width="848" height="{height-2}" rx="22" fill="#fbf8fe" stroke="#e6dcee"/>
<rect x="1" y="1" width="848" height="5" rx="2.5" fill="url(#accent)"/>{inner}
</svg>'''

def text(x,y,value,size=13, color="#675775",weight="400",anchor="start"):
    return f'<text x="{x}" y="{y}" font-family="system-ui, sans-serif" font-size="{size}" fill="{color}" font-weight="{weight}" text-anchor="{anchor}">{escape(str(value))}</text>'

def graph(days):
    end = max(days)
    dates = [end-timedelta(days=i) for i in range(29,-1,-1)]
    vals = [days.get(d,0) for d in dates]
    peak = max(max(vals),1)
    x0, y0, w, h = 68, 82, 710, 128
    points = [(x0+i*w/29, y0+h-v*h/peak) for i,v in enumerate(vals)]
    line = " ".join(f"{x:.2f},{y:.2f}" for x,y in points)
    inner = text(30,42,"Contribution activity",22,"#352344","650") + text(30,64,"Last 30 days · GitHub-visible daily contributions",12)
    for step in range(3):
        yy = y0+h-step*h/2
        inner += f'<path d="M{x0} {yy} H{x0+w}" stroke="#e6dcee" stroke-dasharray="3 5"/>'
        inner += text(58,yy+4,round(peak*step/2),11,anchor="end")
    inner += f'<polygon points="{x0},{y0+h} {line} {x0+w},{y0+h}" fill="url(#area)"/><polyline points="{line}" fill="none" stroke="#9d71cf" stroke-width="3" stroke-linejoin="round" stroke-linecap="round"/>'
    for i,(x,y) in enumerate(points):
        if i in (0,7,14,21,29):
            inner += text(x,232,dates[i].strftime("%m/%d"),11,anchor="middle")
        inner += f'<circle cx="{x:.2f}" cy="{y:.2f}" r="2.4" fill="#9d71cf"><title>{dates[i]}: {vals[i]} contributions</title></circle>'
    inner += text(820,42,f"{sum(vals)}",22,"#8b59bf","650","end")
    inner += text(820,62,"contributions",11,anchor="end")
    return shell("Contribution activity", "Actual GitHub-visible contribution totals over the latest 30 calendar days.",inner,252)

def snake(days):
    end=max(days); start=end-timedelta(days=363)
    sunday=start-timedelta(days=(start.weekday()+1)%7)
    cols=(end-sunday).days//7+1
    if cols>54: raise ValueError("Unexpected calendar width")
    spacing=14; x0=(850-cols*spacing)/2; y0=84
    inner=text(30,42,"Contribution snake",22,"#352344","650")+text(30,64,"Past year · animated path over GitHub-visible activity",12)
    active=max((v for d,v in days.items() if d>=start),default=1) or 1
    for d,v in sorted(days.items()):
        if not start<=d<=end: continue
        col,row=divmod((d-sunday).days,7)
        x,y=x0+col*spacing,y0+row*spacing
        level=0 if v==0 else min(4,1+(v-1)*4//active)
        inner += f'<rect x="{x:.1f}" y="{y:.1f}" width="11" height="11" rx="2.4" fill="{PALETTE[level]}"><title>{d}: {v} contributions</title></rect>'
    # The path is decorative and does not modify or invent contributions.
    pts=[]
    for row in range(7):
        xs=range(cols) if row%2==0 else range(cols-1,-1,-1)
        pts.extend((x0+c*spacing+5.5,y0+row*spacing+5.5) for c in xs)
    path="M"+" L".join(f"{x:.1f} {y:.1f}" for x,y in pts)
    length=sum(abs(x-u)+abs(y-v) for (x,y),(u,v) in zip(pts,pts[1:]))
    inner += f'''<path d="{path}" fill="none" stroke="#e788b8" stroke-width="5" stroke-linecap="round" stroke-linejoin="round" stroke-dasharray="40 {length+60}" stroke-dashoffset="40" opacity=".9"><animate attributeName="stroke-dashoffset" from="40" to="-{length}" dur="24s" repeatCount="indefinite"/></path>
<circle r="3.5" fill="#bd528e"><animateMotion path="{path}" dur="24s" repeatCount="indefinite"/></circle>'''
    inner += text(30,202,"GitHub-visible counts · animation for decoration",11)
    for i,color in enumerate(PALETTE):
        inner += f'<rect x="{730+i*14}" y="191" width="11" height="11" rx="2" fill="{color}"/>'
    return shell("Contribution snake", "Animated snake-style path over the actual GitHub contribution calendar. Animation is decorative.",inner,220)

def render(days, output=ASSETS):
    output.mkdir(exist_ok=True,parents=True)
    for name,image in (("contribution-activity.svg",graph(days)),("contribution-snake.svg",snake(days))):
        (output/name).write_text(image,encoding="utf-8")

if __name__ == "__main__":
    render(fetch_days())
