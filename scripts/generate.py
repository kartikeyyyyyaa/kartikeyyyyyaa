#!/usr/bin/env python3
"""
Profile card generator for github.com/kartikeyyyyyaa

Pulls live data from the GitHub GraphQL API and writes animated SVG cards
into ./assets/. Runs nightly from .github/workflows/profile-cards.yml.

Standard library only - no pip install needed.

Local preview with fake data:   python scripts/generate.py --demo
"""
import base64
import datetime as dt
import html
import json
import math
import os
import random
import sys
import urllib.request

# ---------------------------------------------------------------------------
# EDIT ME
# ---------------------------------------------------------------------------
CONFIG = {
    "username": "kartikeyyyyyaa",
    "display_name": "Kartikeya Shukla",
    "tagline": "CSE Undergrad · Hackathon Builder · Full-Stack + ML + Systems",
    "pills_max": 5,                      # language pills on the hero card
    "ignore_languages": ["Jupyter Notebook", "HTML"],
    # Terminal card. ("$", text) = command, ("", text) = output line
    "terminal": [
        ("$", "cat build_philosophy.txt"),
        ("", "A \"working\" version and a \"finished\" version are different things."),
        ("", "I only ship the second one, on a clock that says I shouldn't have had time to."),
        ("$", "history | tail -5"),
        ("", "gave a rescue-drone swarm a reinforcement-learned survival instinct"),
        ("", "turned an API security tool into a 3D cyberpunk command deck (18h build)"),
        ("", "rewrote \"what will demand be\" into \"what should the operator do about it\""),
        ("", "built a low-cost sensor to catch microplastics before they reach a lab"),
        ("", "asked whether a DBS implant could predict a crisis instead of reacting to one"),
        ("$", "echo $CURRENT_STATE"),
        ("", "awake, mid-build, browser has eleven tabs open"),
    ],
}

# Theme: deep teal night + mint accent
T = {
    "bg0": "#041716", "bg1": "#0a2a28", "bg2": "#0f3b37",
    "panel": "#0b2422", "stroke": "#1d5a53",
    "accent": "#5eead4", "accent2": "#2dd4bf", "accent3": "#99f6e4",
    "text": "#e6fffb", "muted": "#8fbfb8", "dim": "#4f7f78",
}
FONT = "'Segoe UI', Ubuntu, 'Helvetica Neue', Arial, sans-serif"
MONO = "ui-monospace, 'SFMono-Regular', 'Cascadia Code', Consolas, 'Liberation Mono', monospace"
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets")

esc = lambda s: html.escape(str(s), quote=True)


# ---------------------------------------------------------------------------
# Data
# ---------------------------------------------------------------------------
QUERY = """
query($login: String!) {
  user(login: $login) {
    name login avatarUrl(size: 260)
    followers { totalCount }
    repositories(first: 100, ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC) {
      totalCount
      nodes {
        stargazerCount
        languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
          edges { size node { name color } }
        }
      }
    }
    contributionsCollection {
      totalCommitContributions
      totalPullRequestContributions
      restrictedContributionsCount
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date contributionCount weekday } }
      }
    }
  }
}
"""


def gql(token, login):
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": login}}).encode(),
        headers={"Authorization": f"bearer {token}", "User-Agent": "profile-cards"},
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        body = json.load(r)
    if "errors" in body:
        raise SystemExit(f"GraphQL error: {body['errors']}")
    return body["data"]["user"]


def fetch_avatar(url):
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "profile-cards"})
        with urllib.request.urlopen(req, timeout=30) as r:
            mime = r.headers.get("Content-Type", "image/png")
            return f"data:{mime};base64," + base64.b64encode(r.read()).decode()
    except Exception as e:  # noqa: BLE001
        print("avatar fetch failed:", e)
        return None


def summarize(user):
    weeks = user["contributionsCollection"]["contributionCalendar"]["weeks"]
    days = [d for w in weeks for d in w["contributionDays"]]
    langs = {}
    stars = 0
    for repo in user["repositories"]["nodes"]:
        stars += repo["stargazerCount"]
        for e in repo["languages"]["edges"]:
            n = e["node"]["name"]
            if n in CONFIG["ignore_languages"]:
                continue
            cur = langs.setdefault(n, {"size": 0, "color": e["node"]["color"] or T["accent"]})
            cur["size"] += e["size"]
    total_size = sum(v["size"] for v in langs.values()) or 1
    lang_list = sorted(
        ({"name": k, "pct": v["size"] / total_size * 100, "color": v["color"]} for k, v in langs.items()),
        key=lambda x: -x["pct"],
    )

    counts = [d["contributionCount"] for d in days]
    # streaks
    longest = cur = 0
    for c in counts:
        cur = cur + 1 if c > 0 else 0
        longest = max(longest, cur)
    current = 0
    i = len(counts) - 1
    if i >= 0 and counts[i] == 0:
        i -= 1  # today not done yet
    while i >= 0 and counts[i] > 0:
        current += 1
        i -= 1
    busiest = max(days, key=lambda d: d["contributionCount"]) if days else None
    cc = user["contributionsCollection"]
    return {
        "login": user["login"],
        "name": CONFIG["display_name"] or user["name"] or user["login"],
        "avatar": user.get("avatar_data"),
        "followers": user["followers"]["totalCount"],
        "repos": user["repositories"]["totalCount"],
        "stars": stars,
        "langs": lang_list,
        "weeks": weeks,
        "total": cc["contributionCalendar"]["totalContributions"],
        "commits": cc["totalCommitContributions"],
        "prs": cc["totalPullRequestContributions"],
        "active_days": sum(1 for c in counts if c > 0),
        "busiest": busiest,
        "streak_current": current,
        "streak_longest": longest,
    }


def demo_user():
    random.seed(7)
    today = dt.date(2026, 12, 12)
    start = today - dt.timedelta(days=364 + (today.weekday() + 1) % 7)
    weeks, d = [], start
    while d <= today:
        week = []
        for _ in range(7):
            if d > today:
                break
            burst = 1.0 + 2.5 * math.exp(-((d - today).days + 40) ** 2 / 800)
            c = 0 if random.random() < 0.3 else int(random.expovariate(0.25) * burst)
            week.append({"date": d.isoformat(), "contributionCount": c, "weekday": (d.weekday() + 1) % 7})
            d += dt.timedelta(days=1)
        weeks.append({"contributionDays": week})
    total = sum(x["contributionCount"] for w in weeks for x in w["contributionDays"])
    langs = [("Python", 520000, "#3572A5"), ("JavaScript", 410000, "#f1e05a"), ("TypeScript", 150000, "#3178c6"),
             ("GLSL", 60000, "#5686a5"), ("C++", 40000, "#f34b7d"), ("Shell", 9000, "#89e051")]
    return {
        "name": "Kartikeya Shukla", "login": "kartikeyyyyyaa", "avatarUrl": "",
        "followers": {"totalCount": 6},
        "repositories": {"totalCount": 22, "nodes": [
            {"stargazerCount": 3, "languages": {"edges": [{"size": s, "node": {"name": n, "color": c}} for n, s, c in langs]}}
        ]},
        "contributionsCollection": {
            "totalCommitContributions": int(total * 0.8), "totalPullRequestContributions": 31,
            "restrictedContributionsCount": 0,
            "contributionCalendar": {"totalContributions": total, "weeks": weeks},
        },
    }


# ---------------------------------------------------------------------------
# SVG helpers
# ---------------------------------------------------------------------------
def fmt_num(n):
    if n >= 10000:
        return f"{n/1000:.0f}K"
    if n >= 1000:
        return f"{n/1000:.1f}K".replace(".0K", "K")
    return str(n)


def card_defs(w, h, uid):
    """Shared background: gradient, soft glow blobs, faint grid, border."""
    return f"""
  <defs>
    <linearGradient id="bg{uid}" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="{T['bg1']}"/><stop offset=".55" stop-color="{T['bg0']}"/><stop offset="1" stop-color="{T['bg2']}"/>
    </linearGradient>
    <radialGradient id="glow{uid}" cx=".5" cy=".5" r=".5">
      <stop offset="0" stop-color="{T['accent2']}" stop-opacity=".28"/><stop offset="1" stop-color="{T['accent2']}" stop-opacity="0"/>
    </radialGradient>
    <pattern id="grid{uid}" width="28" height="28" patternUnits="userSpaceOnUse">
      <path d="M28 0H0V28" fill="none" stroke="{T['accent']}" stroke-opacity=".05"/>
    </pattern>
    <clipPath id="clip{uid}"><rect width="{w}" height="{h}" rx="22"/></clipPath>
  </defs>
  <g clip-path="url(#clip{uid})">
    <rect width="{w}" height="{h}" fill="url(#bg{uid})"/>
    <rect width="{w}" height="{h}" fill="url(#grid{uid})"/>
    <circle class="drift" cx="{w*0.12}" cy="{h*0.1}" r="{h*0.9}" fill="url(#glow{uid})"/>
    <circle class="drift2" cx="{w*0.92}" cy="{h*0.95}" r="{h*0.8}" fill="url(#glow{uid})"/>
  </g>
  <rect x="1" y="1" width="{w-2}" height="{h-2}" rx="21" fill="none" stroke="{T['stroke']}" stroke-width="2"/>
"""


BASE_CSS = f"""
  text {{ font-family: {FONT}; }}
  .mono {{ font-family: {MONO}; }}
  .fade {{ animation: fade .9s ease-out backwards; }}
  .drift {{ animation: drift 9s ease-in-out infinite alternate; }}
  .drift2 {{ animation: drift 11s ease-in-out infinite alternate-reverse; }}
  @keyframes fade {{ from {{ opacity: 0; transform: translateY(8px); }} }}
  @keyframes drift {{ to {{ transform: translate(30px, 14px); }} }}
"""


def svg(w, h, body, css, title):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
            f'role="img" aria-label="{esc(title)}"><title>{esc(title)}</title>'
            f"<style>{BASE_CSS}{css}</style>{body}</svg>")


# ---------------------------------------------------------------------------
# Card 1: hero
# ---------------------------------------------------------------------------
def hero_card(s):
    W, H = 1200, 360
    cx, cy, r = 150, 165, 92
    if s["avatar"]:
        avatar = (f'<clipPath id="av"><circle cx="{cx}" cy="{cy}" r="{r}"/></clipPath>'
                  f'<image href="{s["avatar"]}" x="{cx-r}" y="{cy-r}" width="{2*r}" height="{2*r}" '
                  f'clip-path="url(#av)" preserveAspectRatio="xMidYMid slice"/>')
    else:
        avatar = (f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{T["panel"]}"/>'
                  f'<text x="{cx}" y="{cy+22}" text-anchor="middle" font-size="64" font-weight="800" '
                  f'fill="{T["accent"]}">{esc(s["name"][:1])}</text>')

    pills, px = [], 268
    for i, lang in enumerate(s["langs"][: CONFIG["pills_max"]]):
        label = lang["name"]
        pw = max(104, 48 + 10.5 * len(label))
        if px + pw > 930:   # keep clear of the stats column
            break
        pills.append(
            f'<g class="fade" style="animation-delay:{1.0 + i*0.12:.2f}s">'
            f'<rect x="{px}" y="262" width="{pw}" height="38" rx="19" fill="{T["panel"]}" '
            f'stroke="{T["accent"]}" stroke-opacity=".55" stroke-width="1.5"/>'
            f'<circle cx="{px+19}" cy="281" r="5" fill="{lang["color"]}"/>'
            f'<text x="{px+32}" y="287" font-size="16" font-weight="700" fill="{T["text"]}">{esc(label)}</text></g>')
        px += pw + 14

    stats = [(fmt_num(s["total"]), "CONTRIBUTIONS / YR"), (fmt_num(s["stars"]), "TOTAL STARS"),
             (str(s["repos"]), "PUBLIC REPOS")]
    stat_svg = []
    for i, (val, label) in enumerate(stats):
        y = 92 + i * 82
        stat_svg.append(
            f'<g class="fade" style="animation-delay:{0.5 + i*0.15:.2f}s">'
            f'<text x="1110" y="{y}" text-anchor="end" font-size="40" font-weight="800" fill="url(#txtgrad)">{val}</text>'
            f'<text x="1110" y="{y+24}" text-anchor="end" font-size="12" font-weight="700" letter-spacing="3.5" '
            f'fill="{T["muted"]}">{label}</text></g>')

    css = f"""
  .ring {{ animation: spin 14s linear infinite; transform-origin: {cx}px {cy}px; }}
  .pulse {{ animation: pulse 2.4s ease-in-out infinite; transform-box: fill-box; transform-origin: center; }}
  @keyframes spin {{ to {{ transform: rotate(360deg); }} }}
  @keyframes pulse {{ 50% {{ opacity: .35; }} }}
"""
    body = card_defs(W, H, "h") + f"""
  <defs>
    <linearGradient id="txtgrad" x1="0" x2="1"><stop offset="0" stop-color="{T['accent3']}"/><stop offset="1" stop-color="{T['accent2']}"/></linearGradient>
    <linearGradient id="ringgrad" x1="0" x2="1"><stop offset="0" stop-color="{T['accent']}"/><stop offset=".5" stop-color="{T['accent']}" stop-opacity=".05"/><stop offset="1" stop-color="{T['accent2']}"/></linearGradient>
  </defs>
  <line x1="955" y1="56" x2="955" y2="306" stroke="{T['stroke']}" stroke-width="1.5"/>
  <circle cx="{cx}" cy="{cy}" r="{r+14}" fill="none" stroke="url(#ringgrad)" stroke-width="3" class="ring" stroke-dasharray="40 14"/>
  <circle cx="{cx}" cy="{cy}" r="{r+4}" fill="{T['bg0']}" stroke="{T['accent']}" stroke-width="3"/>
  {avatar}
  <circle cx="{cx+r*0.72}" cy="{cy+r*0.72}" r="11" fill="{T['accent']}" stroke="{T['bg0']}" stroke-width="4" class="pulse"/>
  <g class="fade" style="animation-delay:.1s">
    <text x="270" y="92" font-size="19" font-weight="700" letter-spacing="1" fill="{T['accent']}" class="mono">@{esc(s['login'])}</text>
  </g>
  <text class="fade" style="animation-delay:.25s" x="266" y="170" font-size="64" font-weight="800" letter-spacing="-1.5" fill="{T['text']}">{esc(s['name'])}</text>
  <text class="fade" style="animation-delay:.45s" x="270" y="216" font-size="20" fill="{T['muted']}">{esc(CONFIG['tagline'])}</text>
  {''.join(pills)}
  {''.join(stat_svg)}
"""
    return svg(W, H, body, css, f"{s['name']} - GitHub profile card")


# ---------------------------------------------------------------------------
# Card 2: isometric contribution city
# ---------------------------------------------------------------------------
def shade(hex_color, f):
    h = hex_color.lstrip("#")
    r, g, b = (int(h[i:i+2], 16) for i in (0, 2, 4))
    return "#%02x%02x%02x" % tuple(max(0, min(255, int(c * f))) for c in (r, g, b))


def city_card(s):
    W, H = 1200, 470
    a, b = 12.0, 4.6        # iso tile half-width / half-height
    max_c = max((d["contributionCount"] for w in s["weeks"] for d in w["contributionDays"]), default=1) or 1
    hmax = 150

    tiles = []
    for wi, week in enumerate(s["weeks"]):
        for d in week["contributionDays"]:
            di = d["weekday"]
            x = (wi - di) * a
            y = (wi + di) * b
            tiles.append((wi + di, wi, di, x, y, d["contributionCount"]))
    tiles.sort(key=lambda t: (t[0], t[1]))

    parts = []
    for order, wi, di, x, y, c in tiles:
        top = (f"{x:.1f},{y:.1f} {x+a:.1f},{y+b:.1f} {x:.1f},{y+2*b:.1f} {x-a:.1f},{y+b:.1f}")
        if c == 0:
            parts.append(f'<polygon points="{top}" fill="{T["accent"]}" fill-opacity=".07" '
                         f'stroke="{T["accent"]}" stroke-opacity=".10" stroke-width=".6"/>')
            continue
        h = max(5, hmax * math.sqrt(c / max_c))
        t = c / max_c
        col = T["accent3"] if t > 0.75 else T["accent"] if t > 0.35 else "#34b5a3" if t > 0.15 else "#23857a"
        yt = y - h
        roof = f"{x:.1f},{yt:.1f} {x+a:.1f},{yt+b:.1f} {x:.1f},{yt+2*b:.1f} {x-a:.1f},{yt+b:.1f}"
        left = f"{x-a:.1f},{yt+b:.1f} {x:.1f},{yt+2*b:.1f} {x:.1f},{y+2*b:.1f} {x-a:.1f},{y+b:.1f}"
        right = f"{x+a:.1f},{yt+b:.1f} {x:.1f},{yt+2*b:.1f} {x:.1f},{y+2*b:.1f} {x+a:.1f},{y+b:.1f}"
        windows = ""
        if h > 40:  # little lit windows on tall towers
            for k in range(int(h // 16) - 1):
                wy = y + 2 * b - 14 - k * 16
                if (wi * 7 + di + k) % 3:
                    windows += (f'<line x1="{x+a*0.3:.1f}" y1="{wy-b*0.3:.1f}" x2="{x+a*0.7:.1f}" y2="{wy-b*0.7:.1f}" '
                                f'stroke="{T["accent3"]}" stroke-opacity=".55" stroke-width="2"/>')
        delay = 0.25 + wi * 0.028 + di * 0.01
        parts.append(
            f'<g class="b" style="animation-delay:{delay:.2f}s">'
            f'<polygon points="{left}" fill="{shade(col, .52)}"/>'
            f'<polygon points="{right}" fill="{shade(col, .72)}"/>'
            f'{windows}'
            f'<polygon points="{roof}" fill="{col}"/></g>')

    xs = [t[3] for t in tiles]
    ys = [t[4] for t in tiles]
    minx, maxx = min(xs) - a, max(xs) + a
    miny, maxy = min(ys) - hmax, max(ys) + 2 * b
    rx0, ry0, rx1, ry1 = 450, 28, 1168, 446          # target region inside the card
    k = min((rx1 - rx0) / (maxx - minx), (ry1 - ry0) / (maxy - miny))
    tx = rx0 + ((rx1 - rx0) - (maxx - minx) * k) / 2 - minx * k
    ty = ry0 + ((ry1 - ry0) - (maxy - miny) * k) / 2 - miny * k
    city_tf = f"translate({tx:.1f},{ty:.1f}) scale({k:.3f})"

    busiest = s["busiest"]
    busy_txt = ""
    if busiest and busiest["contributionCount"]:
        bd = dt.date.fromisoformat(busiest["date"]).strftime("%b %d")
        busy_txt = f"{busiest['contributionCount']} on {bd}"
    rows = [("Active days", str(s["active_days"])), ("Busiest day", busy_txt or "-"),
            ("Current streak", f"{s['streak_current']} days"), ("Longest streak", f"{s['streak_longest']} days")]
    row_svg = "".join(
        f'<g class="fade" style="animation-delay:{0.6 + i*0.12:.2f}s">'
        f'<text x="64" y="{282 + i*36}" font-size="17" fill="{T["muted"]}">{k}</text>'
        f'<text x="380" y="{282 + i*36}" text-anchor="end" font-size="17" font-weight="700" fill="{T["accent"]}">{esc(v)}</text></g>'
        for i, (k, v) in enumerate(rows))

    css = """
  .b { animation: rise .9s cubic-bezier(.2,.8,.2,1) backwards; transform-box: fill-box; transform-origin: 50% 100%; }
  @keyframes rise { from { transform: scaleY(0); opacity: 0; } }
"""
    body = card_defs(W, H, "c") + f"""
  <g class="fade">
    <text x="64" y="80" font-size="14" font-weight="700" letter-spacing="5" fill="{T['accent']}" class="mono">CONTRIBUTION CITY</text>
    <text x="60" y="160" font-size="76" font-weight="800" letter-spacing="-2" fill="{T['text']}">{fmt_num(s['total'])}</text>
    <text x="64" y="196" font-size="19" font-weight="600" fill="{T['accent']}">contributions in the last year</text>
    <text x="64" y="226" font-size="14" fill="{T['dim']}">one building per day · height = commits</text>
  </g>
  <line x1="64" y1="248" x2="380" y2="248" stroke="{T['stroke']}"/>
  {row_svg}
  <g transform="{city_tf}">{''.join(parts)}</g>
"""
    return svg(W, H, body, css, "Contribution city - the last year of commits as a skyline")


# ---------------------------------------------------------------------------
# Card 3: numbers + languages
# ---------------------------------------------------------------------------
def numbers_card(s):
    W, H = 1200, 310
    tiles = [(fmt_num(s["commits"]), "commits this year"), (str(s["prs"]), "pull requests"),
             (str(s["repos"]), "public repos"), (str(s["followers"]), "followers")]
    tw, gap = 250, 20
    tile_svg = []
    for i, (v, k) in enumerate(tiles):
        col, row = i % 2, i // 2
        x = 48 + col * (tw + gap)
        y = 78 + row * 100
        tile_svg.append(
            f'<g class="fade" style="animation-delay:{0.15 + i*0.1:.2f}s">'
            f'<rect x="{x}" y="{y}" width="{tw}" height="84" rx="14" fill="{T["panel"]}" stroke="{T["stroke"]}"/>'
            f'<text x="{x+22}" y="{y+46}" font-size="34" font-weight="800" fill="{T["text"]}">{esc(v)}</text>'
            f'<text x="{x+22}" y="{y+70}" font-size="13" fill="{T["muted"]}">{esc(k)}</text></g>')

    langs = s["langs"][:6]
    other = 100 - sum(l["pct"] for l in langs)
    if other > 0.5:
        langs = langs + [{"name": "Other", "pct": other, "color": T["dim"]}]
    bx, by, bw = 640, 118, 512
    bar, cur = [], bx
    for i, l in enumerate(langs):
        w = bw * l["pct"] / 100
        bar.append(f'<rect class="grow" style="animation-delay:{0.3 + i*0.08:.2f}s" x="{cur:.1f}" y="{by}" '
                   f'width="{max(w-2,1):.1f}" height="16" fill="{l["color"]}"/>')
        cur += w
    legend = []
    for i, l in enumerate(langs):
        col, row = i % 3, i // 3
        lx, ly = bx + col * 172, by + 56 + row * 46
        legend.append(
            f'<g class="fade" style="animation-delay:{0.6 + i*0.07:.2f}s">'
            f'<circle cx="{lx+6}" cy="{ly-5}" r="6" fill="{l["color"]}"/>'
            f'<text x="{lx+20}" y="{ly}" font-size="15" font-weight="600" fill="{T["text"]}">{esc(l["name"])}</text>'
            f'<text x="{lx+20}" y="{ly+17}" font-size="12" fill="{T["muted"]}">{l["pct"]:.1f}%</text></g>')

    css = """
  .grow { animation: grow 1s cubic-bezier(.2,.8,.2,1) backwards; transform-box: fill-box; transform-origin: 0 50%; }
  @keyframes grow { from { transform: scaleX(0); } }
"""
    body = card_defs(W, H, "n") + f"""
  <text x="48" y="54" font-size="14" font-weight="700" letter-spacing="5" fill="{T['accent']}" class="mono">BY THE NUMBERS</text>
  <text x="640" y="54" font-size="14" font-weight="700" letter-spacing="5" fill="{T['accent']}" class="mono">LANGUAGES</text>
  <text x="640" y="92" font-size="14" fill="{T['dim']}">by code size across public repos</text>
  {''.join(tile_svg)}
  <clipPath id="barclip"><rect x="{bx}" y="{by}" width="{bw}" height="16" rx="8"/></clipPath>
  <rect x="{bx}" y="{by}" width="{bw}" height="16" rx="8" fill="{T['panel']}"/>
  <g clip-path="url(#barclip)">{''.join(bar)}</g>
  {''.join(legend)}
"""
    return svg(W, H, body, css, "GitHub numbers and language breakdown")


# ---------------------------------------------------------------------------
# Card 4: terminal (whoami)
# ---------------------------------------------------------------------------
def terminal_card(_s):
    lines = CONFIG["terminal"]
    W, lh = 1200, 30
    out, y, t = [], 100, 0.3
    for kind, text in lines:
        if kind == "$":
            if out:
                y += 10
            out.append(
                f'<g class="type" style="animation-delay:{t:.2f}s">'
                f'<text x="52" y="{y}" font-size="17" class="mono"><tspan fill="{T["accent"]}">❯ </tspan>'
                f'<tspan fill="{T["text"]}" font-weight="700">{esc(text)}</tspan></text></g>')
            t += 0.55
        else:
            out.append(f'<text class="fade mono" style="animation-delay:{t:.2f}s" x="74" y="{y}" font-size="16" '
                       f'fill="{T["muted"]}">{esc(text)}</text>')
            t += 0.18
        y += lh
    H = y + 30
    cursor_y = y - lh
    css = f"""
  .type {{ animation: type .5s steps(20) backwards; clip-path: inset(0 0 0 0); }}
  @keyframes type {{ from {{ clip-path: inset(0 100% 0 0); }} }}
  .cursor {{ animation: blink 1s step-end infinite; }}
  @keyframes blink {{ 50% {{ opacity: 0; }} }}
  text.fade {{ font-family: {MONO}; }}
"""
    body = card_defs(W, H, "t") + f"""
  <rect x="0" y="0" width="{W}" height="50" rx="22" fill="{T['panel']}" fill-opacity=".7"/>
  <rect x="0" y="28" width="{W}" height="22" fill="{T['panel']}" fill-opacity=".7"/>
  <line x1="0" y1="50" x2="{W}" y2="50" stroke="{T['stroke']}"/>
  <circle cx="34" cy="25" r="7" fill="#ff5f57"/><circle cx="58" cy="25" r="7" fill="#febc2e"/><circle cx="82" cy="25" r="7" fill="#28c840"/>
  <text x="{W/2}" y="31" text-anchor="middle" font-size="14" fill="{T['muted']}" class="mono">kartikeya@github: ~/whoami</text>
  {''.join(out)}
  <rect class="cursor" x="74" y="{cursor_y + 12}" width="10" height="3" fill="{T['accent']}"/>
"""
    return svg(W, H, body, css, "whoami terminal")


# ---------------------------------------------------------------------------
def main():
    os.makedirs(OUT, exist_ok=True)
    if "--demo" in sys.argv:
        user = demo_user()
        user["avatar_data"] = None
        if len(sys.argv) > 2 and os.path.exists(sys.argv[-1]):
            with open(sys.argv[-1], "rb") as f:
                user["avatar_data"] = "data:image/png;base64," + base64.b64encode(f.read()).decode()
    else:
        token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
        if not token:
            raise SystemExit("Set GITHUB_TOKEN (or run with --demo)")
        user = gql(token, CONFIG["username"])
        user["avatar_data"] = fetch_avatar(user["avatarUrl"])
    s = summarize(user)
    cards = {"hero.svg": hero_card(s), "city.svg": city_card(s),
             "numbers.svg": numbers_card(s), "terminal.svg": terminal_card(s)}
    for name, content in cards.items():
        with open(os.path.join(OUT, name), "w", encoding="utf-8") as f:
            f.write(content)
        print(f"wrote assets/{name} ({len(content)//1024} KB)")


if __name__ == "__main__":
    main()
