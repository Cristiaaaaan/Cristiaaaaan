"""Builds the animated SVG cards in assets/ from live GitHub data. Run: python scripts/build.py (needs gh CLI + Pillow)."""
import hashlib, io, json, random, re, subprocess, urllib.request
from datetime import date
from pathlib import Path
from xml.etree import ElementTree
from xml.sax.saxutils import escape
from PIL import Image

OUT = Path(__file__).resolve().parent.parent / "assets"
W = 900
FONT = "ui-monospace, SFMono-Regular, 'SF Mono', Menlo, Consolas, 'Liberation Mono', monospace"
ACCENT, DIM, BG, LINE = "#39d353", "#161b22", "#0d1117", "#262c36"
LEVELS = [DIM, "#0e4429", "#006d32", "#26a641", ACCENT]  # GitHub's contribution greens
IGNORED_LANGS = {"BBCode", "Go Template"}  # docs/config markup, not code

QUERY = """query{viewer{login avatarUrl(size:96) repositories(ownerAffiliations:OWNER,first:100){totalCount nodes{languages(first:20){edges{size node{name}}}}}
contributionsCollection{totalCommitContributions contributionCalendar{totalContributions weeks{contributionDays{date contributionCount}}}}}}"""

FONT5x7 = {
    "C": [".###.", "#...#", "#....", "#....", "#....", "#...#", ".###."],
    "R": ["####.", "#...#", "#...#", "####.", "#.#..", "#..#.", "#...#"],
    "I": [".###.", "..#..", "..#..", "..#..", "..#..", "..#..", ".###."],
    "S": [".####", "#....", "#....", ".###.", "....#", "....#", "####."],
    "T": ["#####", "..#..", "..#..", "..#..", "..#..", "..#..", "..#.."],
    "A": [".###.", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"],
    "N": ["#...#", "##..#", "#.#.#", "#..##", "#...#", "#...#", "#...#"],
    "B": ["####.", "#...#", "#...#", "####.", "#...#", "#...#", "####."],
    "D": ["####.", "#...#", "#...#", "#...#", "#...#", "#...#", "####."],
    "E": ["#####", "#....", "#....", "####.", "#....", "#....", "#####"],
    "K": ["#...#", "#..#.", "#.#..", "##...", "#.#..", "#..#.", "#...#"],
    "M": ["#...#", "##.##", "#.#.#", "#.#.#", "#...#", "#...#", "#...#"],
    "O": [".###.", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."],
    "P": ["####.", "#...#", "#...#", "####.", "#....", "#....", "#...."],
    "U": ["#...#", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."],
    "W": ["#...#", "#...#", "#...#", "#.#.#", "#.#.#", "##.##", "#...#"],
    "X": ["#...#", "#...#", ".#.#.", "..#..", ".#.#.", "#...#", "#...#"],
    "+": [".....", "..#..", "..#..", "#####", "..#..", "..#..", "....."],
    " ": [".....", ".....", ".....", ".....", ".....", ".....", "....."],
}

COMMITS = [  # newest first, shown as `git log --graph`
    ("(HEAD -> main)", "building Nexum: custom items, blocks and furniture for vanilla clients"),
    ("", "shipped StarBoard 2.0: real-time Starlink dashboard in Rust + gRPC"),
    ("", "published the Door+ public API on JitPack, docs on GitHub Pages"),
    ("", "wrote DiskBoard: parallel disk usage analyzer in C# / .NET 8"),
    ("", "init: Computer Science @ University of Rome Tor Vergata"),
]

SKILLS = [
    ("rust", "Rust", "desktop apps (wry, tao) · async servers (tokio, axum) · gRPC (tonic)"),
    ("openjdk", "Java", "Paper plugins · multi-module Gradle · NMS across versions · JitPack"),
    ("dotnet", "C# / .NET", "WinForms on .NET 8 · owner-drawn GDI+ controls · parallel I/O"),
    ("javascript", "Web", "vanilla HTML, CSS, JS · live charts · i18n · light/dark themes"),
    ("materialformkdocs", "Docs", "MkDocs wikis on GitHub Pages · PDF export"),
    ("git", "Tools", "Git · GitHub · Cargo · Gradle · dotnet · Python scripts"),
]

PROJECTS = [
    ("StarBoard", "public", "Rust", "Real-time Starlink dashboard: one executable,", "desktop window or headless web server."),
    ("Nexum", "private", "Java", "Custom items, blocks and furniture for Paper,", "resource pack built automatically."),
    ("Door+", "public api", "Java", "Big animated doors for Paper, public API on", "JitPack and a full MkDocs wiki."),
    ("DiskBoard", "public", "C#", "Disk usage analyzer for Windows: parallel", "scan, searchable folder tree."),
]


def svg(name, height, body, delays, out=OUT):
    # every animated element shares one cycle: build in, hold, fade out, rebuild
    cycle = max(12.0, (max(delays, default=0) + 7) / 0.88)
    doc = f"""<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{height}" viewBox="0 0 {W} {height}">
<style>
text{{font-family:{FONT};fill:#e8e8ea;font-size:13px}} .m{{fill:#8b8b93}} .a{{fill:{ACCENT}}} .b{{font-weight:700}}
.p{{animation:pop {cycle:.1f}s infinite backwards;transform-box:fill-box;transform-origin:center}}
.f{{animation:fade {cycle:.1f}s infinite backwards}}
@keyframes pop{{0%{{opacity:0;transform:scale(.2)}}2%,88%{{opacity:1;transform:none}}92%,100%{{opacity:0;transform:scale(.2)}}}}
@keyframes fade{{0%{{opacity:0}}3%,88%{{opacity:1}}92%,100%{{opacity:0}}}}
</style>
<rect x=".5" y=".5" width="{W - 1}" height="{height - 1}" rx="14" fill="{BG}" stroke="{LINE}"/>
{body}
</svg>
"""
    ElementTree.fromstring(doc)  # self-check: output must stay well-formed XML
    (out / f"{name}.svg").write_text(doc, encoding="utf-8")


def cell(x, y, size, fill, delay=None, rx=2):
    anim = "" if delay is None else f' class="p" style="animation-delay:{delay:.2f}s"'
    return f'<rect x="{x}" y="{y}" width="{size}" height="{size}" rx="{rx}" fill="{fill}"{anim}/>'


def text(x, y, content, cls="", delay=None, extra=""):
    classes = " ".join(c for c in [cls, "f" if delay is not None else ""] if c)
    style = f' style="animation-delay:{delay:.2f}s"' if delay is not None else ""
    return f'<text x="{x}" y="{y}" class="{classes}"{style}{extra}>{content}</text>'


def section_title(label, cmd):
    return cell(28, 26, 12, ACCENT) + text(50, 37, label, "b", extra=' font-size="16"') + text(50 + 10 * len(label) + 14, 37, escape(cmd), "m")


def hero(avatar_url):
    img = Image.open(io.BytesIO(urllib.request.urlopen(avatar_url).read())).convert("L").resize((32, 32), Image.LANCZOS)
    rng, parts, delays = random.Random(7), [], []
    for y in range(32):
        for x in range(32):
            lum = img.getpixel((x, y))
            level = 0 if lum < 40 else 1 if lum < 100 else 2 if lum < 160 else 3 if lum < 210 else 4
            d = None if level == 0 else rng.uniform(0, 2.2)
            parts.append(cell(18 + x * 8, 17 + y * 8, 7, LEVELS[level], d, rx=1.5))
            if d is not None:
                delays.append(d)
    col = 0
    for ch in "CRISTIAN":
        for r, row in enumerate(FONT5x7[ch]):
            for c, on in enumerate(row):
                d = 0.8 + (col + c) * 0.06 if on == "#" else None
                parts.append(cell(306 + (col + c) * 12, 34 + r * 12, 10, ACCENT if d else DIM, d))
                if d:
                    delays.append(d)
        col += 6
    parts += [
        text(306, 170, "Software developer · Rust · Java · C# · Web", "b", 3.8, ' font-size="17"'),
        cell(306, 191, 9, ACCENT) + text(322, 200, "Italy · CS student @ University of Rome Tor Vergata", "m", 4.2),
        text(306, 236, "I build desktop tools, real-time dashboards", "", 4.6),
        text(306, 256, "and Minecraft server plugins.", "", 4.8),
    ]
    svg("hero", 290, "\n".join(parts), delays + [4.8])


def about():
    parts, delays, y0 = [section_title("about", "git log --graph")], [], 78
    parts.append(f'<rect x="38" y="{y0}" width="2" height="{36 * (len(COMMITS) - 1)}" fill="{LEVELS[1]}"/>')
    for i, (ref, msg) in enumerate(COMMITS):
        d, y = 0.4 + i * 0.45, y0 + i * 36
        sha = hashlib.sha1(msg.encode()).hexdigest()[:7]
        ref_span = f'<tspan class="a b">{escape(ref)} </tspan>' if ref else ""
        parts.append(cell(33, y - 6, 12, ACCENT, d, rx=3))
        parts.append(text(62, y + 4, f'<tspan class="m">{sha} </tspan>{ref_span}{escape(msg)}', "", d + 0.1))
        delays.append(d + 0.1)
    svg("about", y0 + 36 * len(COMMITS) + 6, "\n".join(parts), delays)


def icon_path(slug):
    req = urllib.request.Request(f"https://cdn.simpleicons.org/{slug}", headers={"User-Agent": "Mozilla/5.0"})  # CDN rejects urllib's default UA
    raw = urllib.request.urlopen(req).read().decode()
    return re.search(r'<path d="([^"]+)"', raw).group(1)


def stack():
    parts, delays = [section_title("stack", "ls ~/skills")], []
    for i, (slug, name, desc) in enumerate(SKILLS):
        d, y = 0.4 + i * 0.4, 66 + i * 42
        parts.append(f'<g class="p" style="animation-delay:{d:.2f}s"><g transform="translate(30 {y}) scale(.9167)"><path fill="{ACCENT}" d="{icon_path(slug)}"/></g></g>')
        parts.append(text(68, y + 16, escape(name), "b", d + 0.1, ' font-size="14"'))
        parts.append(text(170, y + 16, escape(desc), "m", d + 0.2))
        delays.append(d + 0.2)
    svg("stack", 66 + 42 * len(SKILLS) + 4, "\n".join(parts), delays)


def stats(data, weeks):
    days = [d for w in weeks for d in w["contributionDays"]]
    langs = {}
    for repo in data["repositories"]["nodes"]:
        for e in repo["languages"]["edges"]:
            if e["node"]["name"] not in IGNORED_LANGS:
                langs[e["node"]["name"]] = langs.get(e["node"]["name"], 0) + e["size"]
    rows = [
        ("repos", data["repositories"]["totalCount"]),
        ("commits · 12 mo", data["contributionsCollection"]["totalCommitContributions"]),
        ("active days", sum(1 for d in days if d["contributionCount"])),
        ("languages", len(langs)),
    ]
    parts, delays = [section_title("stats", "gh api /users/cristiaaaaan")], []
    top_value = max(v for _, v in rows) or 1
    for i, (label, value) in enumerate(rows):
        y = 74 + i * 38
        parts.append(text(28, y + 11, label, "m"))
        parts.append(text(150, y + 11, str(value), "b a", extra=' font-size="15"'))
        for k in range(max(1, round(value * 26 / top_value)) if value else 0):  # bar length proportional, 26 squares max
            d = 0.3 + i * 0.3 + k * 0.05
            parts.append(cell(190 + k * 13, y, 10, ACCENT if k % 5 else LEVELS[3], d))
            delays.append(d)
    # waffle chart: 100 squares split by bytes of code per language (largest remainder)
    total = sum(langs.values())
    top = sorted(langs.items(), key=lambda kv: -kv[1])
    shares = [(n, s * 100 / total) for n, s in top]
    counts = {n: int(p) for n, p in shares}
    for n, p in sorted(shares, key=lambda np_: -(np_[1] - int(np_[1])))[: 100 - sum(counts.values())]:
        counts[n] += 1
    palette = [ACCENT, LEVELS[3], LEVELS[2], "#9be9a8", "#e8e8ea", LEVELS[1], "#033a16"]
    colors = {n: palette[i % len(palette)] for i, (n, _) in enumerate(top)}
    squares = [colors[n] for n, _ in top for _ in range(counts[n])]
    for k, color in enumerate(squares):
        d = 0.6 + k * 0.025
        parts.append(cell(560 + (k % 10) * 14, 66 + (k // 10) * 14, 11, color, d))
    delays.append(0.6 + len(squares) * 0.025)
    parts.append(text(560, 226, "languages · bytes of code", "m"))
    for i, (n, p) in enumerate(shares):
        y = 70 + i * 20
        parts.append(cell(722, y, 10, colors[n]) + text(740, y + 9, f"{escape(n)} {p:.1f}%", ""))
    svg("stats", 246, "\n".join(parts), delays)


def streak(weeks, total):
    counts = sorted(d["contributionCount"] for w in weeks for d in w["contributionDays"] if d["contributionCount"])
    q = [counts[int(len(counts) * f)] for f in (0.25, 0.5, 0.75)] if counts else [1, 1, 1]
    parts, delays = [section_title("streak", "git log --since='1 year ago'")], []
    best = run = active = 0
    month_seen = None
    for wi, week in enumerate(weeks):
        x = 62 + wi * 15
        for day in week["contributionDays"]:
            dt = date.fromisoformat(day["date"])
            n = day["contributionCount"]
            if dt.day <= 7 and dt.month != month_seen and dt.weekday() == 6 and wi < len(weeks) - 2:
                month_seen = dt.month
                parts.append(text(x, 66, dt.strftime("%b"), "m", extra=' font-size="11"'))
            level = 0 if n == 0 else 1 if n <= q[0] else 2 if n <= q[1] else 3 if n <= q[2] else 4
            d = 0.3 + wi * 0.04
            parts.append(cell(x, 76 + (dt.weekday() + 1) % 7 * 15, 12, LEVELS[level], d))
            active += n > 0
            run = run + 1 if n else 0
            best = max(best, run)
        delays.append(0.3 + wi * 0.04)
    for label, row in (("Mon", 1), ("Wed", 3), ("Fri", 5)):
        parts.append(text(28, 86 + row * 15, label, "m", extra=' font-size="11"'))
    parts.append(text(62, 210, f"{total} contributions in the last year · {active} active days · longest streak {best} days", "m", delays[-1]))
    svg("streak", 230, "\n".join(parts), delays)


def projects():
    parts, delays = [section_title("projects", "gh repo list --pinned")], []
    for i, (name, vis, lang, l1, l2) in enumerate(PROJECTS):
        x, y, d = 28 + (i % 2) * 428, 62 + (i // 2) * 120, 0.4 + i * 0.4
        parts.append(f'<g class="f" style="animation-delay:{d:.2f}s"><rect x="{x}" y="{y}" width="416" height="106" rx="10" fill="#131820" stroke="{LINE}"/>'
                     + cell(x + 18, y + 18, 11, ACCENT) + text(x + 38, y + 28, escape(name), "b", extra=' font-size="15"')
                     + f'<rect x="{x + 416 - 18 - len(vis) * 8 - 16}" y="{y + 14}" width="{len(vis) * 8 + 16}" height="20" rx="10" fill="none" stroke="#3a3a42"/>'
                     + text(x + 416 - 18 - len(vis) * 8 - 8, y + 28, vis, "m", extra=' font-size="11"')
                     + text(x + 18, y + 56, escape(l1), "m") + text(x + 18, y + 74, escape(l2), "m")
                     + cell(x + 18, y + 86, 9, ACCENT) + text(x + 33, y + 95, lang, "", extra=' font-size="12"') + "</g>")
        delays.append(d)
    svg("projects", 62 + 120 * 2 + 4, "\n".join(parts), delays)


def main():
    data = json.loads(subprocess.run(["gh", "api", "graphql", "-f", f"query={QUERY}"], capture_output=True, text=True, check=True).stdout)["data"]["viewer"]
    cal = data["contributionsCollection"]["contributionCalendar"]
    OUT.mkdir(exist_ok=True)
    hero(data["avatarUrl"])
    about()
    stack()
    stats(data, cal["weeks"])
    streak(cal["weeks"], cal["totalContributions"])
    projects()


if __name__ == "__main__":
    main()
