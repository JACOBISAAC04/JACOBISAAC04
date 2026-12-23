"""Draws assets/scoreboard.svg from GitHub contribution data (standard library only)."""
import json, os, sys, urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

USER = os.environ.get("GH_USER", "JACOBISAAC04")
HERE = Path(__file__).parent
OUT = HERE.parent.parent / "assets" / "scoreboard.svg"
GLYPHS = json.loads((HERE / "glyphs.json").read_text())
Y, C, M, P, G, O = "#FFE81A", "#22F0FF", "#FF2E9A", "#8A3CFF", "#3BFF6B", "#FF8A1A"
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


def day(d, year=False):
    return f"{d:%b} {d.day}".upper() + (f" {d.year}" if year else "")


def text(s, x, y, size, col, anchor=0, attr=""):
    """Pixel text; size is a glyph's width in px, y is the baseline."""
    k = size / 8
    x -= len(s) * size * anchor
    g = "".join(f'<path transform="translate({i * 8})" d="{GLYPHS[c]}"/>' for i, c in enumerate(s) if GLYPHS[c])
    return f'<g fill="{col}" transform="translate({x:.1f} {y}) scale({k:g})" {attr}>{g}</g>'


BALL = ["....XXXX....", "..XXXoXXXX..", ".XXXXoXXXXX.", ".oXXXoXXXXo.", "XXooXoXXooXX", "XXXXooooXXXX",
        "XXXXXoXXXXXX", "XXooXoXXooXX", ".oXXXoXXXXo.", ".XXXXoXXXXX.", "..XXXoXXXX..", "....XXXX...."]
FLAME = ["....X.......", "....XX......", "...XXX..X...", "..XXXXXXX...", "..XXoXXXXX..", ".XXXooXXXX..",
         ".XXooooXXXX.", ".XXooooooXX.", ".XXooooooXX.", "..XXooooXX..", "...XXXXXX..."]
TROPHY = ["..XXXXXXXX..", "XXXXoXXXXXXX", "X.XXoXXXXX.X", "X.XXoXXXXX.X", ".XXXXXXXXXX.", "...XXXXXX...",
          "....XXXX....", ".....XX.....", ".....XX.....", "...XXXXXX...", "..XXXXXXXX.."]
COIN = ["....XXXX....", "..XXXXXXXX..", ".XXXooooXXX.", ".XXoXXXXXXX.", "XXXoXXXXXXXX", "XXXoXXXXXXXX",
        "XXXoXXXXXXXX", "XXXoXXXXXXXX", ".XXoXXXXXXX.", ".XXXooooXXX.", "..XXXXXXXX..", "....XXXX...."]


def sprite(rows, s, col, dark):
    d = {"X": "", "o": ""}
    for j, r in enumerate(rows):
        for i, c in enumerate(r):
            if c != ".":
                d[c] += f"M{i * s} {j * s}h{s}v{s}h-{s}z"
    return f'<path fill="{col}" d="{d["X"]}"/><path fill="{dark}" d="{d["o"]}"/>'


def render(days, today):
    s = stats(days, today)
    css, out = [], []
    # --- stat cards
    since = f"SINCE {s['first']:%b %Y}".upper() if s["first"] else "NEW PLAYER"
    if s["cur"]:
        combo = ("ON FIRE!" if s["cur"] >= 3 else "COMBO STARTED", O)
    else:
        combo = (f"LAST PLAYED {day(s['last'])}" if s["last"] else "PRESS START", "#cfcfcf")
    bestsub = f"{day(s['best_from'])} - {day(s['best_to'])}" if s["best"] else "NO COMBO YET"
    unit = lambda n: "DAY" if n == 1 else "DAYS"
    cards = [("TOTAL SCORE", str(s["total"]), "PTS", since, C, "#06555c", COIN, "#0a6b73", "#cfcfcf"),
             ("CURRENT COMBO", str(s["cur"]), unit(s["cur"]), combo[0], O, "#6b3300", FLAME, Y, combo[1]),
             ("BEST COMBO", str(s["best"]), unit(s["best"]), bestsub, M, "#5c0d36", TROPHY, "#fff", "#cfcfcf")]
    for i, (lab, num, un, sub, col, sh, icon, dark, subcol) in enumerate(cards):
        x, y, w, h = 50 + i * 376, 112, 340, 168
        nx = x + 22 + len(num) * 56 + 14
        out.append(f'<path fill="{sh}" d="M{x + 8} {y + 8}h{w}v{h}h-{w}z"/><path fill="{col}" d="M{x} {y}h{w}v{h}h-{w}z"/>'
                   f'<path fill="#07031a" d="M{x + 4} {y + 4}h{w - 8}v{h - 8}h-{w - 8}z"/>'
                   + text(lab, x + 22, y + 38, 14, col) + text(num, x + 26, y + 116, 56, sh) + text(num, x + 22, y + 112, 56, "#fff")
                   + (text(un, nx, y + 112, 14, col) if nx + len(un) * 14 < x + 262 else "")
                   + text(sub, x + 22, y + 148, 13, subcol)
                   + f'<g class="ic" style="animation-delay:-{i * .4:.1f}s"><g transform="translate({x + 264} {y + 54})">{sprite(icon, 5, col, dark)}</g></g>')
    # --- weekly skyline
    base, step, bw, x0 = 548, 38, 30, 50
    sunday = today - timedelta((today.weekday() + 1) % 7)
    weeks = [sunday - timedelta(7 * (WEEKS - 1 - i)) for i in range(WEEKS)]
    tot = [sum(days.get(w + timedelta(k), 0) for k in range(7)) for w in weeks]
    top = max(max(tot), 1)
    hop, n = .32, WEEKS
    dur = (n + 4) * hop
    pct = lambda t: f"{t / dur * 100:.2f}%"
    tops = []
    for i, (w, v) in enumerate(zip(weeks, tot)):
        x = x0 + i * step
        blocks = max(1, round(v / top * 11)) if v else 0
        for b in range(max(blocks, 1)):
            col = "#1d1d2b" if not v else (C if b < 4 else P if b < 7 else M if b < 10 else Y)
            hh = 11 if v else 5
            out.append(f'<rect class="{"bk" if v else ""}" x="{x}" y="{base - hh - b * 14}" width="{bw}" height="{hh}" fill="{col}" style="--c:{col};animation-delay:{i * hop + b * .03:.2f}s"/>')
        tops.append(base - (blocks * 14 if v else 5) - 2)
        if v == top and v:
            out.append(text("TOP", x + 15, base - blocks * 14 - 12, 10, Y, .5, 'class="bl"'))
        if i == 0 and weeks[1].month == w.month or i and w.month != weeks[i - 1].month:
            out.append(text(f"{w:%b}".upper(), x, base + 26, 12, "#8b8b8b"))
    css.append(f".bk{{animation:bk {dur:.2f}s linear infinite}}@keyframes bk{{0%{{fill:#fff}}{pct(.5)},100%{{fill:var(--c)}}}}")
    # --- ball bounces along the skyline and into the hoop
    R, rx, ry = 18, 1100, 404
    up = "animation-timing-function:cubic-bezier(.2,.6,.5,1)"
    dn = "animation-timing-function:cubic-bezier(.5,0,.8,.4)"
    fy, fx = [], []
    for i, ty in enumerate(tops):
        fy.append(f"{pct(i * hop)}{{transform:translateY({ty - R}px);{up}}}")
        fx.append(f"{pct(i * hop)}{{transform:translateX({x0 + i * step + 15}px)}}")
        nxt = tops[i + 1] if i + 1 < n else None
        if nxt is not None:
            fy.append(f"{pct((i + .5) * hop)}{{transform:translateY({min(ty, nxt) - R - 34}px);{dn}}}")
    t0 = (n - 1) * hop
    fy += [f"{pct(t0 + .5)}{{transform:translateY({min(ry - 74, tops[-1] - 60)}px);{dn}}}", f"{pct(t0 + .85)}{{transform:translateY({ry}px)}}",
           f"{pct(t0 + 1.2)}{{transform:translateY({base - R}px);{up}}}", f"{pct(t0 + 1.4)}{{transform:translateY({base - R - 30}px);{dn}}}",
           f"{pct(t0 + 1.6)},100%{{transform:translateY({base - R}px)}}"]
    fx.append(f"{pct(t0 + .8)},100%{{transform:translateX({rx}px)}}")
    css.append(f"@keyframes by{{{''.join(fy)}}}@keyframes bx{{{''.join(fx)}}}.by{{transform:translateY({tops[0] - R}px);animation:by {dur:.2f}s linear infinite}}"
               f".bx{{transform:translateX({x0 + 15}px);animation:bx {dur:.2f}s linear infinite}}"
               f"@keyframes sw{{0%,{pct(t0 + .85)}{{opacity:0;transform:none}}{pct(t0 + .86)}{{opacity:1}}100%{{opacity:1;transform:translateY(-14px)}}}}.sw{{opacity:0;animation:sw {dur:.2f}s linear infinite}}"
               f"@keyframes nt{{0%,{pct(t0 + .85)},{pct(t0 + 1.2)},100%{{transform:none}}{pct(t0 + .95)}{{transform:scaleY(1.35)}}}}.nt{{transform-origin:{rx}px {ry}px;animation:nt {dur:.2f}s linear infinite}}")
    net = "".join(f"M{rx - 26 + k * 10} {ry + 5}l{(2.5 - k) * 3:.0f} 30" for k in range(6)) + f"M{rx - 24} {ry + 15}h48M{rx - 21} {ry + 25}h42"
    hoop = (f'<path fill="#2b2b2b" d="M{rx + 40} {ry - 40}h8v{base - ry + 40}h-8z"/><path fill="#F4F4F4" d="M{rx + 30} {ry - 62}h9v76h-9z"/>'
            f'<path fill="{M}" d="M{rx + 30} {ry - 34}h9v26h-9z"/>')
    ball = f'<g class="bx"><g class="by"><g class="sp"><g transform="translate(-18 -18)">{sprite(BALL, 3, O, "#3a1a00")}</g></g></g></g>'
    rim = f'<path class="nt" fill="none" stroke="#E6E6E6" stroke-width="2" d="{net}"/><path fill="{M}" d="M{rx - 30} {ry}h60v5h-60z"/>'
    swish = f'<g class="sw">{text("SWISH!", rx, ry - 82, 16, G, .5)}</g>'
    label = (f"GitHub activity. {s['total']} total contributions, current streak {s['cur']} {unit(s['cur']).lower()}, "
             f"longest streak {s['best']} {unit(s['best']).lower()}. Open to internships.")
    title = "".join(text("HIGH SCORES", 50 + d, 78 + d, 36, c) for d, c in ((8, P), (4, M), (0, Y)))
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 660" width="1200" height="660" role="img" aria-label="{label}">
<defs><pattern id="g" width="40" height="40" patternUnits="userSpaceOnUse"><path stroke="#121212" d="M0 .5h40M.5 0v40"/></pattern><pattern id="l" width="4" height="4" patternUnits="userSpaceOnUse"><path fill-opacity=".24" d="M0 0h4v2H0z"/></pattern><clipPath id="c"><rect width="1200" height="660" rx="10"/></clipPath></defs>
<style>.bl{{animation:bl 1s steps(1) infinite}}@keyframes bl{{50%{{opacity:0}}}}.ic{{animation:ic 1.2s steps(2) infinite}}@keyframes ic{{50%{{transform:translateY(-8px)}}}}.sp{{animation:sp 1.2s steps(8) infinite}}@keyframes sp{{to{{transform:rotate(360deg)}}}}{"".join(css)}@media(prefers-reduced-motion:reduce){{*{{animation:none!important}}}}</style>
<g clip-path="url(#c)"><path d="M0 0h1200v660H0z"/><path fill="url(#g)" d="M0 0h1200v660H0z"/>
{title}{text(f"LAST {WEEKS} WEEKS", 1150, 70, 14, C, 1)}
{"".join(out)}
<path fill="{O}" d="M0 {base}h1200v4H0z"/>{hoop}{ball}{rim}{swish}
<path fill="{Y}" d="M0 594h1200v66H0z"/>{text("CONTINUE?", 50, 636, 18, "#000", 0, 'class="bl"')}{text("OPEN TO INTERNSHIPS + COLLABS", 1150, 636, 18, "#000", 1)}
<path fill="url(#l)" d="M0 0h1200v660H0z"/></g></svg>
'''


if __name__ == "__main__":
    OUT.write_text(render(*fetch()))
