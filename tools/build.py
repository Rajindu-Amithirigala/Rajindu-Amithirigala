#!/usr/bin/env python3
"""Draws the profile graphics in assets/ on the paper scroll.

    python tools/build.py            redraw from tools/data.json
    python tools/build.py --refresh  fetch fresh GitHub data first (used by the workflow)

Edit DETAILS to change the whoami card, and tools/icons.json for the tech strip.
Standard library only; --refresh also needs git on the PATH.
"""
import base64
import datetime as dt
import json
import os
import pathlib
import subprocess
import sys
import tempfile
import textwrap
import urllib.parse
import urllib.request
from html import escape

USER = "Rajindu-Amithirigala"
ROOT = pathlib.Path(__file__).resolve().parent.parent
TOOLS = ROOT / "tools"

# ------------------------------------------------------------ your details
DETAILS = {
    "lines": [
        "second-year Software Engineering undergraduate at the University of Westminster.",
        "based in Colombo, Sri Lanka.",
    ],
    "rows": [
        ("FOCUS", "Cyber Security · AI/ML · Web Development · UI/UX Design"),
        ("BUILDING", "Personal projects"),
        ("BEYOND", "Club leadership · Sports"),
    ],
}

# ------------------------------------------------------------ your projects
# (file name, title, description, tech stack). Each card links to its repo in README.md.
PROJECTS = [
    ("flood", "Flood Prediction Model",
     "Flood early-warning system for Sri Lanka's Kelani River basin. Work in progress: building the training data.",
     ["Python", "pandas", "pdfplumber", "BeautifulSoup", "NASA IMERG"]),
    ("url", "Malicious URL Detection",
     "Classifies URLs as phishing, benign, defacement or malware using a soft-voting ensemble.",
     ["Python", "scikit-learn", "XGBoost", "pandas", "Jupyter"]),
    ("camread", "CamRead",
     "Reads hand gestures from your webcam in real time and replies with animated GIFs.",
     ["Python", "OpenCV", "MediaPipe", "NumPy", "Tkinter"]),
    ("cashease", "CashEase",
     "Offline desktop app for tracking weekly spending, with low-budget alerts and local storage.",
     ["Python", "Tkinter", "pandas", "Pillow"]),
]

# Shown under the language bars when none of your scanned code uses them.
# This is your own list, not a measurement, so it gets no percentage.
ALSO_USED = ["Java", "JavaScript", "TypeScript", "Shell", "HTML", "CSS", "SQL"]

# Languages counted from file extensions. Notebooks count their code cells only.
EXTENSIONS = {
    ".py": "Python", ".ipynb": "Python", ".java": "Java", ".js": "JavaScript",
    ".jsx": "JavaScript", ".ts": "TypeScript", ".tsx": "TypeScript", ".html": "HTML",
    ".css": "CSS", ".sh": "Shell", ".go": "Go", ".sql": "SQL", ".c": "C", ".h": "C",
    ".cpp": "C++", ".hpp": "C++", ".cs": "C#", ".php": "PHP", ".kt": "Kotlin",
    ".swift": "Swift", ".dart": "Dart", ".rs": "Rust", ".rb": "Ruby", ".r": "R",
}
SKIP_DIRS = {"node_modules", "venv", ".venv", "dist", "build", "target", "vendor"}



# ------------------------------------------------------------ data
def api(path):
    req = urllib.request.Request("https://api.github.com" + path,
                                 headers={"Accept": "application/vnd.github+json", "User-Agent": USER})
    if os.environ.get("GITHUB_TOKEN"):
        req.add_header("Authorization", "Bearer " + os.environ["GITHUB_TOKEN"])
    with urllib.request.urlopen(req, timeout=30) as res:
        return json.load(res)


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], check=True,
                          capture_output=True, text=True).stdout


def code_size(path):
    if path.suffix == ".ipynb":
        try:
            cells = json.loads(path.read_text(encoding="utf-8"))["cells"]
        except (ValueError, KeyError):
            return 0
        return sum(len("".join(c.get("source", "")).encode()) for c in cells if c.get("cell_type") == "code")
    return path.stat().st_size


def scan(repo_dirs, public_repos, followers, today):
    """Summarise cloned repositories. repo_dirs maps repository name -> path."""
    sizes, in_repos, days, months = {}, {}, set(), {}
    total = this_year = projects = 0
    for name, repo in repo_dirs.items():
        # Commits written by the account owner; bot commits are left out.
        for line in git(repo, "log", "--format=%ad%x09%an", "--date=short").splitlines():
            date, author = line.split("\t", 1)
            if not author.lower().startswith("rajindu"):
                continue
            total += 1
            months[date[:7]] = months.get(date[:7], 0) + 1
            if date[:4] == str(today.year):
                this_year += 1
                days.add(date)
        if name.lower() == USER.lower():
            continue  # the profile repo is not a project
        projects += 1
        own = {}
        for rel in git(repo, "ls-files", "-z").split("\0"):
            p = pathlib.PurePosixPath(rel)
            lang = EXTENSIONS.get(p.suffix.lower())
            f = repo / rel
            if lang and not SKIP_DIRS & set(p.parts) and f.is_file() and not f.is_symlink():
                own[lang] = own.get(lang, 0) + code_size(f)
        for lang, n in own.items():
            sizes[lang] = sizes.get(lang, 0) + n
            in_repos[lang] = in_repos.get(lang, 0) + 1
    window = []
    y, m = today.year, today.month
    for _ in range(12):
        window.append([f"{y}-{m:02d}", months.get(f"{y}-{m:02d}", 0)])
        y, m = (y, m - 1) if m > 1 else (y - 1, 12)
    return {
        "updated": today.isoformat(), "public_repos": public_repos, "followers": followers,
        "scanned_repos": len(repo_dirs), "projects": projects, "commits_total": total,
        "commits_year": this_year, "active_days_year": len(days),
        "months": window[::-1], "language_bytes": sizes, "repo_languages": in_repos,
    }


def refresh():
    # PROFILE_TOKEN (optional) also counts your private repositories. Only the
    # totals end up in the graphics: no repository names or code.
    private = os.environ.get("PROFILE_TOKEN")
    if private:
        os.environ["GITHUB_TOKEN"] = private
        listing = "/user/repos?affiliation=owner&visibility=all"
        basic = base64.b64encode(f"x-access-token:{private}".encode()).decode()
        # Passed through the environment so the token never appears in a command or URL.
        os.environ.update(GIT_CONFIG_COUNT="1", GIT_CONFIG_KEY_0="http.https://github.com/.extraheader",
                          GIT_CONFIG_VALUE_0="AUTHORIZATION: basic " + basic)
    else:
        listing = f"/users/{USER}/repos?type=owner"
    user = api(f"/users/{urllib.parse.quote(USER)}")
    repos, page = [], 1
    while True:
        batch = api(f"{listing}&per_page=100&page={page}")
        repos += batch
        if len(batch) < 100:
            break
        page += 1
    with tempfile.TemporaryDirectory() as tmp:
        dirs = {}
        for r in repos:
            if r["fork"] or (r["private"] and not private) or r["size"] == 0:
                continue
            dest = pathlib.Path(tmp) / r["name"]
            subprocess.run(["git", "clone", "--quiet", r["clone_url"], str(dest)], check=True)
            dirs[r["name"]] = dest
        return scan(dirs, user["public_repos"], user["followers"], dt.date.today())


# ------------------------------------------------------------ the scroll
# The README is one tall scroll, 1000 units wide, cut into slices that README.md
# stacks without gaps: name -> (x, y, width, height). After changing these, run
# tools/cut_scroll.py to cut the background again. Keep rows at least 80 tall: on
# phones a shorter row is lower than a line of text, which opens a gap.
# The gap between streak-left and streak-right holds the live streak card (832 x 200).
CARD_GAP = 20
CARD_ROW = 184 + CARD_GAP
ROWS = [
    (112, [("top", 1000)]),
    (82, [("linkedin", 290), ("instagram", 220), ("links-end", 490)]),
    (640, [("intro", 1000)]),
    (CARD_ROW, [("project-flood", 500), ("project-url", 500)]),
    (CARD_ROW, [("project-camread", 500), ("project-cashease", 500)]),
    (802, [("telemetry", 1000)]),
    (200, [("streak-left", 84), (None, 832), ("streak-right", 84)]),
    (400, [("footer", 1000)]),
]
SLICES, HEIGHT = {}, 0
for _h, _row in ROWS:
    _x = 0
    for _name, _w in _row:
        if _name:
            SLICES[_name] = (_x, HEIGHT, _w, _h)
        _x += _w
    HEIGHT += _h

L, R = 84, 916  # left and right edge of the content
INK, SOFT, FAINT, RED, CARD = "#1e1e1e", "#5f5a54", "#cfc9c0", "#9e3226", "#f8f6ee"
FONTS = {"head": "sporting-grotesque", "body": "manrope", "mono": "dm-mono"}


# ------------------------------------------------------------ drawing
def text(x, y, s, size=11, spacing=0, anchor="start", cls="mono", fill=INK, extra=""):
    return (f'<text x="{x}" y="{y}" font-size="{size}" letter-spacing="{spacing}" '
            f'text-anchor="{anchor}" class="{cls}" fill="{fill}" {extra}>{escape(str(s))}</text>')


def line(x1, y1, x2, y2, color=FAINT):
    return f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{color}"/>'


def box(x, y, w, h):
    return f'<rect x="{x + .5}" y="{y + .5}" width="{w - 1}" height="{h - 1}" fill="{CARD}" fill-opacity=".82" stroke="{FAINT}"/>'


def move(y, body):
    return f'<g transform="translate(0 {y})">{body}</g>'


def data_uri(path, mime):
    return f"data:{mime};base64," + base64.b64encode(path.read_bytes()).decode()


def svg(name, label, body="", css=""):
    """One slice of the scroll with body drawn on it. Fonts and picture are
    embedded because GitHub blocks SVGs from loading other files."""
    _, _, w, h = SLICES[name]
    fonts = "".join(
        f'@font-face{{font-family:{c};font-weight:200 800;src:url({data_uri(TOOLS / "fonts" / (f + ".woff2"), "font/woff2")}) format("woff2")}}'
        for c, f in FONTS.items() if f'class="{c}"' in body)
    return f'''<svg viewBox="0 0 {w} {h}" width="{w}" height="{h}" fill="none" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="{escape(label)}">
<style>
{fonts}
.head{{font-family:head,Arial,sans-serif}}
.body{{font-family:body,Arial,sans-serif;font-weight:500}}
.mono{{font-family:mono,ui-monospace,Menlo,Consolas,monospace}}
.rise{{opacity:0;animation:rise .7s cubic-bezier(.2,.7,.2,1) forwards}}
@keyframes rise{{from{{opacity:0;transform:translateY(8px)}}to{{opacity:1;transform:translateY(0)}}}}
.grow{{transform:scaleX(0);transform-box:fill-box;transform-origin:left;animation:grow 1.1s cubic-bezier(.2,.7,.2,1) forwards}}
@keyframes grow{{to{{transform:scaleX(1)}}}}
.draw{{stroke-dasharray:1200;stroke-dashoffset:1200;animation:draw 2.2s cubic-bezier(.6,0,.2,1) .4s forwards}}
@keyframes draw{{to{{stroke-dashoffset:0}}}}
{css}
@media (prefers-reduced-motion:reduce){{.rise,.grow,.draw,.marquee{{animation:none}}.rise{{opacity:1}}.grow{{transform:scaleX(1)}}.draw{{stroke-dashoffset:0}}}}
</style>
<image width="{w}" height="{h}" preserveAspectRatio="none" href="{data_uri(TOOLS / "scroll" / (name + ".webp"), "image/webp")}"/>
{body}
</svg>
'''


def delay(i, step=.12):
    return f'style="animation-delay:{i * step:.2f}s"'


def section(num, title, end=R):
    """Section heading with a brush stroke that draws itself."""
    start = 172 + len(title) * 20
    return (text(L, 58, num, 34, cls="head", fill=RED) + text(150, 56, title, 19, 3, cls="head")
            + f'<path class="draw" d="M{start} 50C{start + 120} 46 {end - 160} 53 {end} 49" stroke="{INK}" stroke-width="2" stroke-linecap="round"/>')


def button(x, y, w, label, icon=""):
    return (f'<rect x="{x}" y="{y}" width="{w}" height="42" fill="#0b0b0c"/>{icon}'
            + text(x + w / 2 + (12 if icon else 0), y + 26, label, 13, 1.5, "middle", fill="#f3f1ec"))


def instagram_icon(x, y):
    return (f'<g transform="translate({x} {y})" stroke="#f3f1ec" stroke-width="1.6"><rect x="1" y="1" width="14" height="14" rx="4"/>'
            '<circle cx="8" cy="8" r="3.4"/><circle cx="12" cy="4" r=".6" fill="#f3f1ec"/></g>')


def project(slug, title, description, tools):
    x = L if SLICES[f"project-{slug}"][0] == 0 else 12
    o = [box(x, 0, 404, CARD_ROW - CARD_GAP), text(x + 22, 42, title, 19, cls="head")]
    for i, row in enumerate(textwrap.wrap(description, 50)):
        o.append(text(x + 22, 74 + i * 21, row, 14, cls="body", fill=SOFT))
    o += [line(x + 22, 138, x + 382, 138), text(x + 22, 162, " · ".join(tools), 10.4, fill=RED)]
    return svg(f"project-{slug}", f"{title}: {description} Built with {', '.join(tools)}.", "".join(o))


def whoami():
    out, y = [], 24
    for i, s in enumerate(DETAILS["lines"]):
        out.append(f'<g class="rise" {delay(i + 1)}>{text(L, y, s, 17, cls="body")}</g>')
        y += 29
    out.append(line(L, y - 4, 730, y - 4))
    y += 32
    for i, (k, v) in enumerate(DETAILS["rows"]):
        out.append(f'<g class="rise" {delay(i + 3)}>{text(L, y, k, 12, 2.5, fill=RED)}{text(194, y, v, 16, cls="body")}</g>')
        y += 34
    return "".join(out)


def stack(items):
    step = 112
    span = step * len(items)
    tiles = []
    for copy in range(2):  # drawn twice so the loop has no seam
        for i, it in enumerate(items):
            x = L + 24 + copy * span + i * step
            tiles.append(f'<rect x="{x}" y="20" width="64" height="64" fill="{INK}" fill-opacity=".04" stroke="{FAINT}"/>')
            if it["path"]:
                tiles.append(f'<path transform="translate({x + 17} 37) scale(1.25)" fill="{INK}" d="{it["path"]}"/>')
            else:  # no brand icon available: show initials
                tiles.append(text(x + 32, 59, it["name"][:3] if it["name"] == "SQL" else it["name"][:2], 20, anchor="middle"))
            tiles.append(text(x + 32, 110, it["name"], 12, anchor="middle", fill=SOFT))
    w = R - L
    body = f'''<defs><linearGradient id="e"><stop offset="0" stop-color="#fff" stop-opacity="0"/><stop offset=".08" stop-color="#fff"/><stop offset=".92" stop-color="#fff"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>
<mask id="m" maskUnits="userSpaceOnUse" x="{L}" y="0" width="{w}" height="132"><rect x="{L}" width="{w}" height="132" fill="url(#e)"/></mask></defs>
{box(L, 0, w, 132)}<g mask="url(#m)"><g class="marquee">{"".join(tiles)}</g></g>'''
    css = (f".marquee{{animation:mq {len(items) * 2}s linear infinite}}"
           f"@keyframes mq{{from{{transform:translateX(0)}}to{{transform:translateX(-{span}px)}}}}")
    return body, css


def intro():
    items = json.loads((TOOLS / "icons.json").read_text(encoding="utf-8"))
    strip, css = stack(items)
    body = (section("01", "WHOAMI", 700) + move(96, whoami()) + move(292, section("02", "STACK"))
            + move(384, strip) + move(536, section("03", "PROJECTS")))
    label = " ".join(DETAILS["lines"] + [f"{k}: {v}." for k, v in DETAILS["rows"]])
    return svg("intro", label + " Tech stack: " + ", ".join(i["name"] for i in items), body, css)


def shares(counts, limit):
    ranked = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
    if len(ranked) > limit:
        ranked = ranked[:limit - 1] + [("Other", sum(v for _, v in ranked[limit - 1:]))]
    return ranked


def telemetry(d):
    o = [line(L, 40, R, 40, INK), text(L, 28, "TELEMETRY — WHAT THE HANDS ARE DOING", 12, 2.5),
         text(R, 28, f"UPDATED {d['updated']}", 12, 1.5, "end", fill=RED),
         line(348, 64, 348, 312), line(676, 64, 676, 312),
         text(L, 78, "LANGUAGE DISTRIBUTION · BY SIZE", 10.5, .7, fill=SOFT)]
    langs = shares(d["language_bytes"], 6)
    total = sum(v for _, v in langs) or 1
    top = max((v for _, v in langs), default=1) or 1
    for i, (name, v) in enumerate(langs):
        y, w = 108 + i * 36, max(2, round(200 * v / top))
        pct = 100 * v / total
        o.append(text(L, y, name.lower(), 12.5))
        o.append(f'<rect class="grow" x="{L}" y="{y + 7}" width="{w}" height="7" fill="{INK}" {delay(i + 2)}/>')
        o.append(text(L + 8 + w, y + 15, "<1%" if pct < 1 else f"{pct:.0f}%", 11.5, fill=SOFT))

    o.append(text(376, 78, "COMMIT VELOCITY · LAST 12 MONTHS", 10.5, .7, fill=SOFT))
    months = d["months"]
    peak = max((n for _, n in months), default=1) or 1
    pts = [(384 + i * 260 / 11, 260 - 140 * n / peak) for i, (_, n) in enumerate(months)]
    o.append(line(376, 260, 652, 260))
    o.append(f'<polyline class="draw" stroke="{INK}" stroke-width="2" stroke-linejoin="round" points="'
             + " ".join(f"{x:.1f},{y:.1f}" for x, y in pts) + '"/>')
    for i, ((x, y), (key, n)) in enumerate(zip(pts, months)):
        mon = dt.date.fromisoformat(key + "-01").strftime("%b")
        now = i == len(months) - 1  # the current month is the red sun
        shift = 8 if not now and y - pts[i + 1][1] > 30 else 0  # clear a steep line
        o.append(f'<g class="rise" {delay(i + 6)}><circle cx="{x:.1f}" cy="{y:.1f}" r="{5 if now else 3}" fill="{RED if now else INK}"/>'
                 + (text(f"{x - shift:.1f}", f"{y - 11:.1f}", n, 11.5, anchor="middle", fill=RED if now else INK) if n else "")
                 + text(f"{x:.1f}", 279, mon[0], 11, anchor="middle", fill=SOFT) + "</g>")
    first, last = (dt.date.fromisoformat(months[i][0] + "-01").strftime("%b %Y") for i in (0, -1))
    o.append(text(376, 308, f"{first} → {last}".upper(), 11, 1.2, fill=SOFT))

    also = [n.lower() for n in ALSO_USED if n not in d["language_bytes"]]
    if also:
        o += [line(L, 332, R, 332), text(L, 358, "ALSO IN MY TOOLKIT", 11, 1.2, fill=SOFT),
              text(256, 358, " · ".join(also), 12.5)]

    counters = [(d["public_repos"], "REPOSITORIES"), (d["commits_total"], "COMMITS"),
                (d["active_days_year"], f"ACTIVE DAYS IN {d['updated'][:4]}"),
                (len(d["language_bytes"]), "LANGUAGES IN CODE")]
    for i, (n, label) in enumerate(counters):
        y = 118 + i * 60
        o.append(f'<g class="rise" {delay(i + 4)}>{text(700, y, n, 32, cls="head")}'
                 f'{text(700, y + 18, label, 11, .8, fill=SOFT)}</g>')
    label = ", ".join(f"{n} {l.lower()}" for n, l in counters)
    if also:
        label += ". Also in my toolkit: " + ", ".join(also)
    body = section("04", "TELEMETRY") + move(84, "".join(o)) + move(482, github_stats(d))
    return svg("telemetry", "Development telemetry: " + label, body)


def github_stats(d):
    o = [box(L, 0, 404, 296), box(512, 0, 404, 296),
         text(108, 40, "GITHUB STATS", 14, 1, cls="head"), line(108, 58, 464, 58, INK),
         text(536, 40, "LANGUAGES BY REPOSITORY", 14, 1, cls="head"), line(536, 58, 892, 58, INK)]
    year = d["updated"][:4]
    rows = [("PUBLIC REPOSITORIES", d["public_repos"]), (f"{year} COMMITS", d["commits_year"]),
            ("TOTAL COMMITS", d["commits_total"]), ("PROJECTS", d["projects"]), ("FOLLOWERS", d["followers"])]
    for i, (k, v) in enumerate(rows):
        y = 96 + i * 41
        o.append(f'<g class="rise" {delay(i + 1)}>{text(108, y, k, 12.5, 1, fill=SOFT)}{text(464, y, v, 16, anchor="end", cls="head")}</g>')
    langs = shares(d.get("repo_languages", d.get("primary_languages", {})), 5)
    top = max((v for _, v in langs), default=1) or 1
    for i, (name, v) in enumerate(langs):
        y = 96 + i * 41
        o.append(text(536, y, name.upper(), 12.5, fill=SOFT))
        o.append(f'<rect x="650" y="{y - 10}" width="206" height="10" fill="{INK}" fill-opacity=".08"/>')
        o.append(f'<rect class="grow" x="650" y="{y - 10}" width="{206 * v / top:.0f}" height="10" fill="{INK}" {delay(i + 1)}/>')
        o.append(text(892, y, v, 16, anchor="end", cls="head"))
    return "".join(o)


def draw(d):
    files = {
        "top": svg("top", ""), "links-end": svg("links-end", ""),
        "linkedin": svg("linkedin", "LinkedIn", button(L, 28, 190, "LINKEDIN")),
        "instagram": svg("instagram", "Instagram", button(0, 28, 200, "INSTAGRAM", instagram_icon(28, 41))),
        "intro": intro(), "telemetry": telemetry(d),
        "streak-left": svg("streak-left", ""), "streak-right": svg("streak-right", ""),
        "footer": svg("footer", "Back to top", line(L, 40, 730, 40) + button(400, 128, 200, "↑ BACK TO TOP")),
    }
    for slug, *card in PROJECTS:
        files[f"project-{slug}"] = project(slug, *card)
    for name, content in files.items():
        (ROOT / "assets" / f"{name}.svg").write_text(content, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    data_file = TOOLS / "data.json"
    if "--refresh" in sys.argv:
        data_file.write_text(json.dumps(refresh(), indent=1) + "\n", encoding="utf-8")
    draw(json.loads(data_file.read_text(encoding="utf-8")))
