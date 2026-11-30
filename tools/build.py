#!/usr/bin/env python3
"""Draws the profile graphics in assets/ (light) and assets/dark/.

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

THEMES = {"": ("#000000", "#ffffff"), "dark": ("#ffffff", "#0d1117")}
HEAD = 'Arial,"Helvetica Neue",Helvetica,sans-serif'
MONO = 'ui-monospace,"SFMono-Regular","SF Mono",Menlo,Consolas,"Liberation Mono",monospace'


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


# ------------------------------------------------------------ drawing
def text(x, y, s, size=11, spacing=0, anchor="start", cls="", extra=""):
    return (f'<text x="{x}" y="{y}" font-size="{size}" letter-spacing="{spacing}" '
            f'text-anchor="{anchor}" class="{cls}" {extra}>{escape(str(s))}</text>')


def line(x1, y1, x2, y2, opacity=1):
    return f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="var(--ink)" opacity="{opacity}"/>'


def svg(w, h, label, body, ink, css=""):
    return f'''<svg viewBox="0 0 {w} {h}" width="{w}" height="{h}" fill="none" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="{escape(label)}">
<style>
:root{{--ink:{ink}}}
.head{{font-family:{HEAD}}}
text{{font-family:{MONO};fill:var(--ink)}}
.rise{{opacity:0;animation:rise .7s cubic-bezier(.2,.7,.2,1) forwards}}
@keyframes rise{{from{{opacity:0;transform:translateY(8px)}}to{{opacity:1;transform:translateY(0)}}}}
.grow{{transform:scaleX(0);transform-box:fill-box;transform-origin:left;animation:grow 1.1s cubic-bezier(.2,.7,.2,1) forwards}}
@keyframes grow{{to{{transform:scaleX(1)}}}}
.draw{{stroke-dasharray:1200;stroke-dashoffset:1200;animation:draw 2.2s cubic-bezier(.6,0,.2,1) .4s forwards}}
@keyframes draw{{to{{stroke-dashoffset:0}}}}
{css}
@media (prefers-reduced-motion:reduce){{.rise,.grow,.draw,.marquee{{animation:none}}.rise{{opacity:1}}.grow{{transform:scaleX(1)}}.draw{{stroke-dashoffset:0}}}}
</style>
{body}
</svg>
'''


def delay(i, step=.12):
    return f'style="animation-delay:{i * step:.2f}s"'


def section(num, title, ink):
    start = 150 + len(title) * 15
    body = (f'<text class="head" x="48" y="68" font-size="52" opacity=".18">{num}</text>'
            + text(128, 58, title, 14, 6, cls="head")
            + f'<line class="draw" x1="{start}" y1="53" x2="790" y2="53" stroke="var(--ink)"/>')
    return svg(1000, 92, f"Section {num}: {title}", body, ink)


def project(title, description, tools, ink):
    # Same box style as the technology tiles in the stack strip.
    o = ['<rect x=".5" y=".5" width="419" height="179" rx="16" stroke="var(--ink)" stroke-opacity=".25" fill="var(--ink)" fill-opacity=".04"/>',
          text(24, 44, title, 20, cls="mono", extra='font-weight="700"')]
    for i, row in enumerate(textwrap.wrap(description, 46)):
        o.append(text(24, 76 + i * 20, row, 13, extra='opacity=".82"'))
    o.append(line(24, 136, 396, 136, .2))
    o.append(text(24, 159, " · ".join(tools), 10.5, extra='opacity=".65"'))
    label = f"{title}: {description} Built with {', '.join(tools)}."
    return svg(420, 180, label, "".join(o), ink)


def whoami(ink):
    out, y = [], 32
    for i, s in enumerate(DETAILS["lines"]):
        out.append(text(48, y, s, 16, cls="rise", extra=delay(i + 1)))
        y += 28
    out.append(line(48, y, 952, y, .35))
    y += 32
    for i, (k, v) in enumerate(DETAILS["rows"]):
        out.append(f'<g class="rise" {delay(i + 3)}>{text(48, y, k, 11, 2.5)}{text(154, y, v, 15)}</g>')
        y += 34
    label = " ".join(DETAILS["lines"] + [f"{k}: {v}." for k, v in DETAILS["rows"]])
    return svg(1000, y - 14, label, "".join(out), ink)


def shares(counts, limit):
    ranked = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
    if len(ranked) > limit:
        ranked = ranked[:limit - 1] + [("Other", sum(v for _, v in ranked[limit - 1:]))]
    return ranked


def telemetry(d, ink):
    o = [line(48, 40, 952, 40), text(48, 28, "TELEMETRY — WHAT THE HANDS ARE DOING", 11, 3.5),
         text(952, 28, f"UPDATED {d['updated']}", 11, 2, "end"),
         line(360, 64, 360, 312, .35), line(688, 64, 688, 312, .35),
         text(48, 78, "LANGUAGE DISTRIBUTION · BY SIZE", 10, 1.5)]
    langs = shares(d["language_bytes"], 6)
    total = sum(v for _, v in langs) or 1
    top = max((v for _, v in langs), default=1) or 1
    for i, (name, v) in enumerate(langs):
        y, w = 108 + i * 38, max(2, round(220 * v / top))
        pct = 100 * v / total
        o.append(text(48, y, name.lower(), 11))
        o.append(f'<rect class="grow" x="48" y="{y + 8}" width="{w}" height="6" fill="var(--ink)" {delay(i + 2)}/>')
        o.append(text(58 + w, y + 15, "<1%" if pct < 1 else f"{pct:.0f}%", 10))

    o.append(text(392, 78, "COMMIT VELOCITY · LAST 12 MONTHS", 10, 1.5))
    months = d["months"]
    peak = max((n for _, n in months), default=1) or 1
    pts = [(392 + i * 264 / 11, 260 - 140 * n / peak) for i, (_, n) in enumerate(months)]
    o.append(line(392, 260, 656, 260))
    o.append('<polyline class="draw" stroke="var(--ink)" stroke-width="1.5" points="'
             + " ".join(f"{x:.1f},{y:.1f}" for x, y in pts) + '"/>')
    for i, ((x, y), (key, n)) in enumerate(zip(pts, months)):
        mon = dt.date.fromisoformat(key + "-01").strftime("%b")
        o.append(f'<g class="rise" {delay(i + 6)}><circle cx="{x:.1f}" cy="{y:.1f}" r="2.5" fill="var(--ink)"/>'
                 + (text(f"{x:.1f}", f"{y - 9:.1f}", n, 10, anchor="middle") if n else "")
                 + text(f"{x:.1f}", 278, mon[0], 9.5, anchor="middle") + "</g>")
    first, last = (dt.date.fromisoformat(months[i][0] + "-01").strftime("%b %Y") for i in (0, -1))
    o.append(text(392, 308, f"{first} → {last}".upper(), 10, 1.5))

    also = [n.lower() for n in ALSO_USED if n not in d["language_bytes"]]
    height = 330
    if also:
        height = 372
        o += [line(48, 332, 952, 332, .35), text(48, 356, "ALSO IN MY TOOLKIT", 10, 1.5),
              text(210, 356, " · ".join(also), 11)]

    counters = [(d["public_repos"], "REPOSITORIES"), (d["commits_total"], "COMMITS"),
                (d["active_days_year"], f"ACTIVE DAYS IN {d['updated'][:4]}"),
                (len(d["language_bytes"]), "LANGUAGES IN CODE")]
    for i, (n, label) in enumerate(counters):
        y = 118 + i * 60
        o.append(f'<g class="rise" {delay(i + 4)}>{text(720, y, n, 40)}{text(800, y - 6, label, 10, 1)}</g>')
    label = ", ".join(f"{n} {l.lower()}" for n, l in counters)
    if also:
        label += ". Also in my toolkit: " + ", ".join(also)
    return svg(1000, height, "Development telemetry: " + label,
               "".join(o), ink)


def github_stats(d, ink):
    box = 'fill="none" stroke="var(--ink)"'
    o = [f'<rect x="24" y="20" width="456" height="270" rx="2" {box}/>',
         f'<rect x="520" y="20" width="456" height="270" rx="2" {box}/>',
         text(52, 58, "GITHUB STATS", 15, 2, extra='font-weight="700"'), line(52, 72, 452, 72),
         text(548, 58, "LANGUAGES BY REPOSITORY", 15, 2, extra='font-weight="700"'), line(548, 72, 948, 72)]
    year = d["updated"][:4]
    rows = [("PUBLIC REPOSITORIES", d["public_repos"]), (f"{year} COMMITS", d["commits_year"]),
            ("TOTAL COMMITS", d["commits_total"]), ("PROJECTS", d["projects"]), ("FOLLOWERS", d["followers"])]
    for i, (k, v) in enumerate(rows):
        y = 110 + i * 36
        o.append(f'<g class="rise" {delay(i + 1)}>{text(52, y, k, 11, 1)}{text(452, y, v, 13, anchor="end")}</g>')
    langs = shares(d.get("repo_languages", d.get("primary_languages", {})), 5)
    top = max((v for _, v in langs), default=1) or 1
    for i, (name, v) in enumerate(langs):
        y = 105 + i * 36
        o.append(text(548, y, name.upper(), 10))
        o.append(f'<rect x="660" y="{y - 11}" width="250" height="12" {box}/>')
        o.append(f'<rect class="grow" x="660" y="{y - 11}" width="{250 * v / top:.0f}" height="12" fill="var(--ink)" {delay(i + 1)}/>')
        o.append(text(948, y, v, 12, anchor="end"))
    return svg(1000, 310, "GitHub statistics and number of projects using each language", "".join(o), ink)


def stack(ink, paper):
    items = json.loads((TOOLS / "icons.json").read_text(encoding="utf-8"))
    step = 112
    span = step * len(items)
    tiles = []
    for copy in range(2):  # drawn twice so the loop has no seam
        for i, it in enumerate(items):
            x = 24 + copy * span + i * step
            tiles.append(f'<rect x="{x}" y="22" width="64" height="64" rx="16" stroke="var(--ink)" stroke-opacity=".25" fill="var(--ink)" fill-opacity=".04"/>')
            if it["path"]:
                tiles.append(f'<path transform="translate({x + 17} 39) scale(1.25)" fill="var(--ink)" d="{it["path"]}"/>')
            else:  # no brand icon available: show initials
                tiles.append(text(x + 32, 61, it["name"][:3] if it["name"] == "SQL" else it["name"][:2], 20, anchor="middle", extra='font-weight="700"'))
            tiles.append(text(x + 32, 112, it["name"], 11, anchor="middle"))
    body = f'''<defs><clipPath id="c"><rect x="1" y="1" width="998" height="132" rx="18"/></clipPath>
<linearGradient id="e" x1="0" x2="1"><stop offset="0" stop-color="{paper}"/><stop offset=".08" stop-color="{paper}" stop-opacity="0"/><stop offset=".92" stop-color="{paper}" stop-opacity="0"/><stop offset="1" stop-color="{paper}"/></linearGradient></defs>
<g clip-path="url(#c)"><rect width="1000" height="134" fill="{paper}"/><g class="marquee">{"".join(tiles)}</g><rect width="1000" height="134" fill="url(#e)"/></g>
<rect x=".5" y=".5" width="999" height="133" rx="18" stroke="var(--ink)" stroke-opacity=".25"/>'''
    css = (f".marquee{{animation:mq {len(items) * 2}s linear infinite}}"
           f"@keyframes mq{{from{{transform:translateX(0)}}to{{transform:translateX(-{span}px)}}}}")
    return svg(1000, 134, "Tech stack: " + ", ".join(i["name"] for i in items), body, ink, css)


def draw(d):
    for sub, (ink, paper) in THEMES.items():
        out = ROOT / "assets" / sub
        out.mkdir(parents=True, exist_ok=True)
        files = {
            "s01": section("01", "WHOAMI", ink), "s02": section("02", "STACK", ink),
            "s03": section("03", "PROJECTS", ink),
            "s04": section("04", "TELEMETRY", ink), "whoami": whoami(ink), "stack": stack(ink, paper),
            "telemetry": telemetry(d, ink), "github-stats": github_stats(d, ink),
        }
        for name, content in files.items():
            (out / f"{name}.svg").write_text(content, encoding="utf-8")
        (out / "projects").mkdir(exist_ok=True)
        for slug, *card in PROJECTS:
            (out / "projects" / f"{slug}.svg").write_text(project(*card, ink), encoding="utf-8")


if __name__ == "__main__":
    data_file = TOOLS / "data.json"
    if "--refresh" in sys.argv:
        data_file.write_text(json.dumps(refresh(), indent=1) + "\n", encoding="utf-8")
    draw(json.loads(data_file.read_text(encoding="utf-8")))
