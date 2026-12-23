"""Draws assets/activity-dark.svg and activity-light.svg from GitHub contribution data (standard library only)."""
import json, os, sys, urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

USER = os.environ.get("GH_USER", "JACOBISAAC04")
HERE = Path(__file__).parent
ASSETS = HERE.parent.parent / "assets"
TYPE = json.loads((HERE / "type.json").read_text(encoding="utf-8"))
THEMES = {
    "dark": dict(ink="#e9edf2", mute="#8d97a5", line="#36404d", soft="#151b23", accent="#ff7a33", on="#14181d"),
    "light": dict(ink="#14181d", mute="#5b6673", line="#c5cdd6", soft="#f3f5f8", accent="#d9500f", on="#ffffff"),
}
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


def text(s, x, y, size, col, face="t", anchor=0, attr=""):
    """Text as outlines, so it looks the same everywhere. Faces: d display, b bold, t text."""
    x -= width(s, size, face) * anchor
    out, adv = [], 0
    for c in s:
        w, d = TYPE[face][c]
        if d:
            out.append(f'<path transform="translate({adv})" d="{d}"/>')
        adv += w
    return f'<g fill="{col}" transform="translate({x:.1f} {y:.1f}) scale({size / 1000:g})" {attr}>{"".join(out)}</g>'


def svg(w, h, body, css, label):
    label = label.replace("&", "&amp;")
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="{label}">'
            f"<style>{css}@media(prefers-reduced-motion:reduce){{*{{animation:none!important}}}}</style>{body}</svg>\n")


def render(days, today, c):
    s = stats(days, today)
    sunday = today - timedelta((today.weekday() + 1) % 7)
    weeks = [sunday - timedelta(7 * (WEEKS - 1 - i)) for i in range(WEEKS)]
    tot = [sum(days.get(w + timedelta(k), 0) for k in range(7)) for w in weeks]
    active = sum(1 for d, n in days.items() if n and d >= weeks[0])
    top = max(max(tot), 1)
    plural = lambda n: "day" if n == 1 else "days"
    first = f"since {s['first']:%B %Y}" if s["first"] else "so far"
    items = [(str(s["total"]), "contributions", first),
             (str(s["best"]), f"{plural(s['best'])} in a row", "longest streak")]
    # A running streak is worth showing; otherwise show how many days had activity.
    items.append((str(s["cur"]), f"{plural(s['cur'])} in a row", "current streak") if s["cur"]
                 else (str(active), f"active {plural(active)}", f"in the last {WEEKS} weeks"))
    out = []
    widths = [width(n, 58, "d") + 12 + max(width(a, 17), width(b, 17)) for n, a, b in items]
    gap, x = (782 - sum(widths)) / 2, 0
    for i, (n, a, b) in enumerate(items):
        out.append(text(n, x, 56, 58, c["ink"], "d"))
        lx = x + width(n, 58, "d") + 12
        out.append(text(a, lx, 34, 17, c["ink"]) + text(b, lx, 56, 17, c["mute"]))
        x += widths[i] + gap
    base, step, bw, hmax = 236, 782 / WEEKS, 18, 124
    for i, (w, v) in enumerate(zip(weeks, tot)):
        x = i * step + (step - bw) / 2
        h = max(v / top * hmax, 8) if v else 3
        col = c["accent"] if v == top else c["ink"] if v else c["line"]
        out.append(f'<rect class="b" style="animation-delay:{i * .03:.2f}s" x="{x:.1f}" y="{base - h:.1f}" width="{bw}" height="{h:.1f}" rx="{min(3, h / 2):.1f}" fill="{col}"/>')
        if v == top and max(tot):
            out.append(text(str(v), x + bw / 2, base - h - 9, 16, c["accent"], "b", .5))
        if i == 0 and weeks[1].month == w.month or i and w.month != weeks[i - 1].month:
            out.append(text(f"{w:%b}", x, base + 26, 16, c["mute"]))
    css = ".b{transform-box:fill-box;transform-origin:50% 100%;animation:b .7s cubic-bezier(.2,.8,.2,1) backwards}@keyframes b{from{transform:scaleY(0)}}"
    label = (f"{s['total']} contributions {first}. Longest streak {s['best']} {plural(s['best'])}. "
             f"Current streak {s['cur']} {plural(s['cur'])}. Weekly activity for the last {WEEKS} weeks.")
    return svg(782, 270, "".join(out), css, label)


if __name__ == "__main__":
    data = fetch()
    for name, colours in THEMES.items():
        (ASSETS / f"activity-{name}.svg").write_text(render(*data, colours), encoding="utf-8")
