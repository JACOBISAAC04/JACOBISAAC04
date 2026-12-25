"""Draws assets/activity.svg from GitHub contribution data (standard library only)."""
import json, math, os, sys, urllib.error, urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

USER = os.environ.get("GH_USER", "JACOBISAAC04")
HERE = Path(__file__).parent
ASSETS = HERE.parent.parent / "assets"
TYPE = json.loads((HERE / "type.json").read_text(encoding="utf-8"))
INK, PAPER, RED, GOLD = "#0f0c0b", "#faf0cd", "#d8231f", "#ffc83a"
WEEKS = 26


def query(q):
    req = urllib.request.Request(
        "https://api.github.com/graphql", json.dumps({"query": q}).encode(),
        {"Authorization": "bearer " + os.environ["GITHUB_TOKEN"], "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        body = json.load(r)
    if body.get("errors"):
        sys.exit(f"GitHub API error: {body['errors']}")
    return body["data"]["user"]


def rest(path):
    """Every item of a paged GitHub REST list."""
    items, page = [], 1
    while True:
        req = urllib.request.Request(
            f"https://api.github.com/{path}{'&' if '?' in path else '?'}per_page=100&page={page}",
            headers={"Authorization": "bearer " + os.environ["GITHUB_TOKEN"], "Accept": "application/vnd.github+json"})
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                batch = json.load(resp)
        except urllib.error.HTTPError as e:
            if e.code == 409:  # empty repository
                return items
            raise
        items += batch
        if len(batch) < 100:
            return items
        page += 1


def claude_days():
    """Commits Claude made for me in my own public repos, which GitHub's graph leaves out."""
    days = {}
    for repo in rest(f"users/{USER}/repos?type=owner"):
        if repo["fork"]:
            continue
        for c in rest(f"repos/{repo['full_name']}/commits?author=claude"):
            d = date.fromisoformat(c["commit"]["author"]["date"][:10])
            days[d] = days.get(d, 0) + 1
    return days


def fetch():
    today = datetime.now(timezone.utc).date()
    start = int(query(f'{{user(login:"{USER}"){{createdAt}}}}')["createdAt"][:4])
    days = {}
    for y in range(start, today.year + 1):
        u = query(f'{{user(login:"{USER}"){{contributionsCollection(from:"{y}-01-01T00:00:00Z",to:"{y}-12-31T23:59:59Z")'
                  '{contributionCalendar{weeks{contributionDays{date contributionCount}}}}}}')
        for w in u["contributionsCollection"]["contributionCalendar"]["weeks"]:
            for d in w["contributionDays"]:
                k = date.fromisoformat(d["date"])
                if k <= today:
                    days[k] = d["contributionCount"]
    for d, n in claude_days().items():
        if d <= today:
            days[d] = days.get(d, 0) + n
    return days, today


def stats(days, today):
    best = run = 0
    best_end = last = first = None
    for d in sorted(days):
        if days[d]:
            run = run + 1 if last == d - timedelta(1) else 1
            first, last = first or d, d
            if run > best:
                best, best_end = run, d
    # a streak survives until a full day has been missed
    cur = run if last and (today - last).days <= 1 else 0
    return dict(total=sum(days.values()), cur=cur, best=best, first=first, last=last,
                best_from=best_end - timedelta(best - 1) if best else None, best_to=best_end)


def width(s, size, face="t"):
    return sum(TYPE[face][c][0] for c in s) * size / 1000


def text(s, x, y, size, col, face="t", anchor=0, stroke=0):
    """Lettering as outlines, so it looks the same everywhere. Faces: d display, t text."""
    x -= width(s, size, face) * anchor
    out, adv = "", 0
    for c in s:
        w, d = TYPE[face][c]
        if d:
            out += f'<path transform="translate({adv})" d="{d}"/>'
        adv += w
    if stroke:
        out = f'<g fill="{INK}" stroke="{INK}" stroke-width="{stroke * 1000 / size:.0f}" stroke-linejoin="round">{out}</g>{out}'
    return f'<g fill="{col}" transform="translate({x:.1f} {y:.1f}) scale({size / 1000:g})">{out}</g>'


def render(days, today):
    s = stats(days, today)
    sunday = today - timedelta((today.weekday() + 1) % 7)
    weeks = [sunday - timedelta(7 * (WEEKS - 1 - i)) for i in range(WEEKS)]
    tot = [sum(days.get(w + timedelta(k), 0) for k in range(7)) for w in weeks]
    active = sum(1 for d, n in days.items() if n and d >= weeks[0])
    top = max(max(tot), 1)
    best_week = max((i for i, v in enumerate(tot) if v == top), default=None)
    plural = lambda n: "day" if n == 1 else "days"
    first = f"since {s['first']:%B %Y}" if s["first"] else "so far"
    if s["cur"]:
        streak = "ACTIVE TODAY" if s["last"] == today else "KEEP IT ALIVE"
    else:
        streak = f"LAST ACTIVE {s['last']:%b} {s['last'].day}".upper() if s["last"] else "READY TO START"
    since = f"SINCE {s['first']:%b %Y}".upper() if s["first"] else "SO FAR"
    longest = f"{s['best_to']:%b %Y}".upper() if s["best"] else "NOT YET"
    items = [(str(s["total"]), "CONTRIBUTIONS", since),
             (str(s["cur"]), "CURRENT STREAK", streak),
             (str(s["best"]), "LONGEST STREAK", longest),
             (str(active), f"ACTIVE {plural(active)}".upper(), f"IN {WEEKS} WEEKS")]
    W, H, base = 772, 372, 312
    out = [f'<path fill="url(#s)" d="M0 0h{W}v{H}H0z"/><path fill="url(#h)" mask="url(#f)" d="M0 0h{W}v{H}H0z"/>']
    # ink speed lines behind the skyline
    cx, cy = 660, 190
    for i in range(46):
        a = i * 2.39996
        r0, r1, da = 230 + 47 * (i * 7 % 5), 900, .004 + .0035 * (i % 3)
        out.append(f'<path fill="{INK}" opacity=".7" d="M{cx + r0 * math.cos(a):.0f} {cy + r0 * math.sin(a):.0f}L{cx + r1 * math.cos(a - da):.0f} {cy + r1 * math.sin(a - da):.0f}L{cx + r1 * math.cos(a + da):.0f} {cy + r1 * math.sin(a + da):.0f}Z"/>')
    # boxes are as wide as their text; everything shrinks together if the numbers get long
    need = lambda k: [width(n, 46 * k, "d") + max(width(a, 14 * k), width(b, 12.5 * k)) + 9 * k + 22 for n, a, b in items]
    k, gap, room = 1, 8, W - 44
    while sum(need(k)) + 3 * gap > room:
        k *= .97
    spare, x = (room - 3 * gap - sum(need(k))) / 4, 22
    for (n, a, b), w in zip(items, need(k)):
        w += spare
        tx = x + 11 + spare / 2
        nx = tx + width(n, 46 * k, "d") + 9 * k
        out.append(f'<path fill="{PAPER}" stroke="{INK}" stroke-width="3" d="M{x:.1f} 22h{w:.1f}v72h-{w:.1f}z"/>'
                   + text(n, tx, 58 + 19 * k, 46 * k, RED, "d") + text(a, nx, 54, 14 * k, INK) + text(b, nx, 54 + 20 * k, 12.5 * k, INK))
        x += w + gap
    step, bw, hmax = (W - 44) / WEEKS, 23, 158
    for i, (w, v) in enumerate(zip(weeks, tot)):
        x = 22 + i * step + (step - bw) / 2
        h = max(v / top * hmax, 10) if v else 4
        hot = i == best_week and v
        # each week is a tower: lit face, inked side
        tower = (f'<path fill="{INK}" d="M{x - 2:.1f} {base}v-{h + 2:.1f}h{bw + 4}v{h + 2:.1f}z"/>'
                 f'<path fill="{GOLD if hot else RED if v else "#5a1418"}" d="M{x + 1:.1f} {base}v-{h - 1:.1f}h{bw - 10}v{h - 1:.1f}z"/>')
        if v:
            tower += "".join(f'<path fill="{INK}" opacity=".55" d="M{x + 3.5:.1f} {base - k:.1f}h3v4h-3zM{x + 8.5:.1f} {base - k:.1f}h3v4h-3z"/>' for k in range(12, int(h) - 5, 11))
            tower += "".join(f'<path fill="{GOLD if hot else RED}" d="M{x + bw - 9:.1f} {base - k:.1f}l9 -4v1.6z"/>' for k in range(4, int(h) - 5, 7))
        out.append(f'<g class="b" style="animation-delay:{i * .03:.2f}s">{tower}</g>')
        if hot:
            out.append(text(str(v), x + bw / 2, base - h - 9, 26, "#fff8e2", "d", .5, 6))
        if i == 0 and weeks[1].month == w.month or i and w.month != weeks[i - 1].month:
            out.append(text(f"{w:%b}".upper(), x - 1, base + 33, 18, "#fff8e2"))
    out.append(f'<path fill="{INK}" opacity=".55" d="M0 {base}h{W}v{H - base}H0z"/><path stroke="{INK}" stroke-width="5" d="M0 {base}h{W}"/>')
    label = (f"{s['total']} contributions {first}, including commits made with Claude. Longest streak {s['best']} {plural(s['best'])}. "
             f"Current streak {s['cur']} {plural(s['cur'])}. Weekly activity for the last {WEEKS} weeks.")
    frame = f"M6 6H{W - 6}V{H - 6}H6Z"
    # month labels sit above the dark strip
    top_text = [o for o in out if 'fill="#fff8e2"' in o]
    out = [o for o in out if o not in top_text] + top_text
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="{label}">'
            '<style>.b{transform-box:fill-box;transform-origin:50% 100%;animation:b .8s cubic-bezier(.2,.9,.3,1) backwards}@keyframes b{from{transform:scaleY(0)}}'
            '@media(prefers-reduced-motion:reduce){*{animation:none!important}}</style>'
            f'<defs><clipPath id="c"><path d="{frame}"/></clipPath><radialGradient id="s" cx=".85" cy=".5" r=".95"><stop stop-color="#ff9a2e"/><stop offset=".45" stop-color="#c8321c"/><stop offset="1" stop-color="#3a0710"/></radialGradient>'
            '<linearGradient id="fg"><stop stop-color="#fff"/><stop offset="1" stop-color="#444"/></linearGradient><mask id="f"><path fill="url(#fg)" d="M0 0h772v372H0z"/></mask>'
            '<pattern id="h" width="7" height="7" patternUnits="userSpaceOnUse" patternTransform="rotate(35)"><circle cx="3.5" cy="3.5" r="1.7" opacity=".45"/></pattern></defs>'
            f'<path fill="#faf7f0" d="M0 0h{W}v{H}H0z"/><g clip-path="url(#c)">{"".join(out)}</g><path fill="none" stroke="{INK}" stroke-width="4" d="{frame}"/></svg>\n')


if __name__ == "__main__":
    (ASSETS / "activity.svg").write_text(render(*fetch()), encoding="utf-8")
