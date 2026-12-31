"""Build the sections below the hero, in the hero's style, from live GitHub data:
obsidra.svg, spotlight.svg, skyline.svg (3D contributions + weekday cadence), projects/*.svg,
recent.svg (live git log), stack.svg, journey.svg. contact/*.svg are static files, edited by hand.

Standard library only. Run: GITHUB_TOKEN=... python3 scripts/build_sections.py
(the token only raises the API rate limit; public data works without it). STATIC=1 freezes animation.
"""
import base64
import datetime as dt
import html
import json
import math
import os
import sys
import textwrap
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_art import FONT, PALETTE, ROOT, SKELETON_CSS, STATIC, USER, fetch_days, skeleton, stats  # noqa: E402

BG, LINE, MUTED, TEXT, GREEN = "#0d1117", "#30363d", "#7d8590", "#e6edf3", "#39d353"
W = 860

FEATURED = {
    "repo": "obsidra",
    "title": "Obsidra",
    "pitch": "A fast, good-looking file manager for every Linux distro. Opens PDFs, documents, archives and media right in the window.",
    "stack": ["Rust", "GTK 4", "libadwaita", "Wayland", "X11"],
    "install": "AppImage · .deb · .rpm · Arch package",
    "shot": "assets/obsidra.webp",  # 824px wide; an SVG in an <img> can only show embedded pictures
}

SPOTLIGHT = {
    "title": "San Uni Academy",
    "host": "sanuniacademy.com",
    "status": "BUILDING",
    "pitch": "Production LMS with its own real-time live classroom, adaptive video streaming & local/global payments.",
    "stack": ["Next.js", "TypeScript", "LiveKit", "PostgreSQL", "Bunny Stream", "SSLCommerz", "Stripe"],
}

# repo, title, one-line pitch, live link (None = source only), domain tag
PROJECTS = [
    ("querymancer", "Querymancer", "Free database manager for Linux and Windows, for SQL, MongoDB and Redis. A fork of DBX.", None, "OPEN SOURCE"),
    ("hyaline", "Hyaline", "A liquid-glass desktop for KDE Plasma 6: top bar, control island, dock and widgets.", None, "OPEN SOURCE"),
    ("holy_quran", "Noor Quran", "Ad-free Quran reader with word-by-word recitation, tafsir and search by meaning.", "https://noorquran.io", "WEB APP"),
    ("dent_assis", "Dent-Assist", "AI voice receptionist for dental clinics: books visits, triages symptoms, talks live.", "https://dent.emon.pro", "VOICE AI"),
    ("codeBridge_live", "CodeBridge Live", "Collaborative dev workspace with live code execution and synced editor state.", "https://code-bridge-one.vercel.app", "COLLAB"),
    ("bismillah_agro", "Bismillah Agro", "Bilingual store for organic products, in Bangla and English, on Next.js and Supabase.", None, "E-COMMERCE"),
]

# Mostly another project's code, so it stays out of the language shares (GitHub does not mark it as a fork).
NOT_MY_CODE = {"querymancer"}

TOOLS = [
    ("frontend", ["Next.js", "React", "Tailwind", "Redux", "GSAP"]),
    ("backend", ["Node.js", "Express", "Socket.io", "Laravel"]),
    ("data", ["PostgreSQL", "Prisma", "Redis", "MongoDB", "Supabase"]),
    ("cloud", ["AWS", "Cloudflare R2", "Nginx", "PM2", "Vercel"]),
    ("ai & media", ["OpenAI", "Vapi.ai", "LiveKit", "Bunny Stream"]),
    ("payments", ["Stripe", "SSLCommerz"]),
]

JOURNEY = [
    ("2024 – now", "Front-End Web Developer", "Lilium Info Tech", "production Next.js platforms, GSAP motion, UI architecture", "work"),
    ("2023 – 2024", "Full-Stack Developer Intern", "IBCS PRIMEx", "full-stack modules in Laravel, PHP and JavaScript", "work"),
    ("2024 – 2028", "B.Sc. Computer Science & Technology", "Bangladesh University", "in progress", "edu"),
    ("2020 – 2024", "Diploma in Computer Science & Engineering", "Habiganj Polytechnic Institute", "completed", "edu"),
]

LANG_COLORS = {
    "TypeScript": "#3178c6", "JavaScript": "#f1e05a", "HTML": "#e34c26", "CSS": "#663399",
    "Python": "#3572A5", "PHP": "#4F5D95", "Shell": "#89e051", "PLpgSQL": "#336791",
    "SCSS": "#c6538c", "Dockerfile": "#384d54", "Makefile": "#427819", "Vue": "#41b883",
    "Go": "#00ADD8", "Rust": "#dea584", "Java": "#b07219", "QML": "#44a51c", "C++": "#f34b7d",
}


def esc(s):
    return html.escape(str(s), quote=True)


def api(path, retries=3):
    req = urllib.request.Request(f"https://api.github.com/{path}", headers={"User-Agent": "profile-art-builder", "Accept": "application/vnd.github+json"})
    if os.environ.get("GITHUB_TOKEN"):
        req.add_header("Authorization", f"Bearer {os.environ['GITHUB_TOKEN']}")
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.loads(r.read() or "null")
        except (TimeoutError, urllib.error.URLError) as e:
            if isinstance(e, urllib.error.HTTPError) or attempt == retries - 1:
                raise
            time.sleep(2)


def shade(hexc, k):
    r, g, b = (int(hexc[i:i + 2], 16) for i in (1, 3, 5))
    return "#%02x%02x%02x" % tuple(max(0, min(255, int(c * k))) for c in (r, g, b))


def chrome(w, cmd):
    """Unified terminal window top bar with prompt + subtle window dots + divider."""
    return (
        f'<text x="20" y="25" class="cmd"><tspan fill="{GREEN}">{USER}</tspan> ~ % {esc(cmd)}</text>'
        f'<circle cx="{w - 44}" cy="22" r="3.5" fill="#ff5f56" opacity=".65"/>'
        f'<circle cx="{w - 32}" cy="22" r="3.5" fill="#ffbd2e" opacity=".65"/>'
        f'<circle cx="{w - 20}" cy="22" r="3.5" fill="#27c93f" opacity=".65"/>'
        f'<line x1="1" y1="36" x2="{w - 1}" y2="36" stroke="#1b222c"/>'
    )


def frame(w, h, body, style, label):
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="{esc(label)}">
<style>text{{font-family:{FONT}}}.cmd{{font-size:12px;font-weight:600;fill:{MUTED}}}{style}{SKELETON_CSS}</style>
<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="10" fill="{BG}" stroke="{LINE}"/>
{skeleton(w, h)}
<g class="bd">{body}</g>
</svg>
"""


def motion(css):
    return "" if STATIC else css


# ---------- featured open-source project ----------
def featured(info, releases, most_starred):
    h, f = 330, FEATURED
    with open(os.path.join(ROOT, f["shot"]), "rb") as img:
        shot = base64.b64encode(img.read()).decode()
    badge = "★ MOST STARRED" if most_starred else "OPEN SOURCE"
    bw = len(badge) * 6.4 + 20
    downloads = sum(a["download_count"] for r in releases for a in r["assets"])
    tiles = ""
    for i, (value, label) in enumerate([
        (f"★ {info['stargazers_count']:,}", "GitHub stars"),
        (f"{downloads:,}", "downloads"),
        (releases[0]["tag_name"] if releases else "—", "latest release"),
    ]):
        x = 24 + i * 124
        tiles += (f'<rect x="{x}" y="184" width="116" height="54" rx="8" fill="#161b22" stroke="{"#21262d" if i else "#238636"}"/>'
                  f'<text x="{x + 12}" y="209" class="n" fill="{TEXT if i else GREEN}">{esc(value)}</text>'
                  f'<text x="{x + 12}" y="227" class="m">{label}</text>')
    chips, x = "", 24
    for t in f["stack"]:
        cw = len(t) * 6.4 + 16
        chips += (f'<rect x="{x:.0f}" y="252" width="{cw:.0f}" height="20" rx="10" fill="#161b22" stroke="{LINE}"/>'
                  f'<text x="{x + cw / 2:.0f}" y="266" class="c" text-anchor="middle">{esc(t)}</text>')
        x += cw + 6
    pitch = "".join(f'<text x="24" y="{132 + i * 17}" class="p">{esc(l)}</text>' for i, l in enumerate(textwrap.wrap(f["pitch"], 50)[:3]))
    body = (
        chrome(W, f"open ~/{f['repo']}")
        + f'<rect x="24" y="54" width="{bw:.0f}" height="20" rx="10" fill="#0e4429" stroke="#238636"/>'
        + f'<text x="{24 + bw / 2:.0f}" y="67" class="st" text-anchor="middle">{badge}</text>'
        + f'<text x="24" y="110" class="t">{esc(f["title"])}</text>'
        + pitch + tiles + chips
        + f'<text x="24" y="294" class="m">{esc(f["install"])}</text>'
        + f'<text x="24" y="312" class="lk">↗ github.com/{USER}/{f["repo"]}</text>'
        + '<clipPath id="s"><rect x="424" y="54" width="412" height="258" rx="8"/></clipPath>'
        + f'<g class="shot"><image href="data:image/webp;base64,{shot}" x="424" y="54" width="412" height="258" preserveAspectRatio="xMidYMid slice" clip-path="url(#s)"/>'
        + f'<rect x="424" y="54" width="412" height="258" rx="8" fill="none" stroke="{LINE}"/></g>'
    )
    style = f""".st{{font-size:9px;font-weight:700;fill:{GREEN};letter-spacing:.08em}}.t{{font-size:30px;font-weight:700;fill:{TEXT}}}.p{{font-size:12px;fill:#9da7b3}}.n{{font-size:17px;font-weight:700}}.m{{font-size:10px;fill:{MUTED}}}.c{{font-size:10.5px;fill:#c9d1d9}}.lk{{font-size:11px;font-weight:600;fill:{GREEN}}}""" + motion("""
.shot{animation:up .7s .35s cubic-bezier(.2,.8,.2,1) both}
@keyframes up{from{opacity:0;transform:translateY(12px)}to{opacity:1;transform:none}}
@media (prefers-reduced-motion:reduce){.shot{animation:none}}""")
    return frame(W, h, body, style, f"{f['title']}: {f['pitch']} {info['stargazers_count']} stars, {downloads} downloads")


# ---------- flagship spotlight ----------
def spotlight():
    h = 136
    sp = SPOTLIGHT
    chips = []
    x = 24
    for i, t in enumerate(sp["stack"]):
        cw = len(t) * 6.4 + 16
        delay = "" if STATIC else f' style="animation-delay:{220 + i * 55}ms"'
        chips.append(
            f'<g class="chip"{delay}><rect x="{x:.0f}" y="100" width="{cw:.0f}" height="20" rx="10" fill="#161b22" stroke="{LINE}"/>'
            f'<text x="{x + cw / 2:.0f}" y="114" class="c" text-anchor="middle">{esc(t)}</text></g>'
        )
        x += cw + 6
    body = (
        chrome(W, "cat ~/current")
        + f'<rect x="24" y="51" width="84" height="20" rx="10" fill="#0e4429" stroke="#238636"/>'
        + f'<circle class="dot" cx="36" cy="61" r="3" fill="{GREEN}"/>'
        + f'<text x="45" y="65" class="st">{esc(sp["status"])}</text>'
        + f'<text x="120" y="66" class="t">{esc(sp["title"])}</text>'
        + f'<text x="{W - 24}" y="65" class="lk" text-anchor="end">↗ {esc(sp["host"])}</text>'
        + f'<text x="24" y="88" class="p">{esc(sp["pitch"])}</text>'
        + "".join(chips)
    )
    style = f""".st{{font-size:9px;font-weight:700;fill:{GREEN};letter-spacing:.08em}}.t{{font-size:17px;font-weight:700;fill:{TEXT}}}.lk{{font-size:11px;font-weight:600;fill:{GREEN}}}.p{{font-size:12px;fill:#9da7b3}}.c{{font-size:10.5px;fill:#c9d1d9}}""" + motion("""
.chip{animation:pop .45s cubic-bezier(.2,.8,.2,1) both;transform-box:fill-box;transform-origin:center}
.dot{animation:blink 2s ease-in-out 3}
@keyframes pop{from{opacity:0;transform:scale(.8)}to{opacity:1;transform:none}}
@keyframes blink{50%{opacity:.3}}
@media (prefers-reduced-motion:reduce){.chip,.dot{animation:none}}""")
    return frame(W, h, body, style, f"Currently building {sp['title']}: {sp['pitch']}")


# ---------- contributions as a 3D skyline + weekday cadence ----------
def skyline(days, s):
    h = 424
    ux, uy, vx, vy = 12.6, 3.3, -9.0, 5.0  # one week along u, one weekday along v
    ox, oy, maxh = 96, 174, 120
    first = dt.date.fromisoformat(days[0]["date"])
    start = first - dt.timedelta(days=(first.weekday() + 1) % 7)
    top = max(d["count"] for d in days) or 1
    cells = []
    wd_totals = [0] * 7  # Sun=0 .. Sat=6
    for d in days:
        day = dt.date.fromisoformat(d["date"])
        w, wd = (day - start).days // 7, (day.weekday() + 1) % 7
        wd_totals[wd] += d["count"]
        cells.append((w, wd, d, day))
    cells.sort(key=lambda c: c[:2])  # week by week: a later week never hides behind an earlier one
    k = 0.84
    ax, ay, bx, by = ux * k, uy * k, vx * k, vy * k
    roof = f"l{ax:.1f} {ay:.1f} {bx:.1f} {by:.1f} {-ax:.1f} {-ay:.1f}z"
    weeks = {}
    best_top = None
    for w, wd, d, day in cells:
        hh = 2 if not d["count"] else 4 + math.sqrt(d["count"] / top) * maxh
        x, y = ox + w * ux + wd * vx, oy + w * uy + wd * vy - hh
        lv = d["level"] if d["count"] else 0
        weeks.setdefault(w, []).append(
            f'<path class="r{lv}" d="M{x + ax:.1f} {y + ay:.1f}l{bx:.1f} {by:.1f}v{hh:.1f}l{-bx:.1f} {-by:.1f}z"/>'
            f'<path class="l{lv}" d="M{x + bx:.1f} {y + by:.1f}l{ax:.1f} {ay:.1f}v{hh:.1f}l{-ax:.1f} {-ay:.1f}z"/>'
            f'<path class="t{lv}" d="M{x:.1f} {y:.1f}{roof}"/>')
        if d is s["best"]:
            best_top = (x + (ax + bx) / 2, y + (ay + by) / 2)
    out = []
    for w, faces in weeks.items():
        delay = "" if STATIC else f' style="animation-delay:{250 + w * 18}ms"'
        out.append(f'<g class="b"{delay}>{"".join(faces)}</g>')
    shades = "".join(f".{face}{i}{{fill:{shade(c, dim)}}}" for i, c in enumerate(["#1b222c"] + PALETTE[1:])
                     for face, dim in (("r", .52), ("l", .78), ("t", 1.22)))
    # month labels along the front edge
    months, seen = [], set()
    for w, wd, d, day in sorted(cells):
        if wd == 6 and day.day <= 7 and (day.year, day.month) not in seen:
            seen.add((day.year, day.month))
            x, y = ox + w * ux + 7 * vx, oy + w * uy + 7 * vy
            months.append(f'<text x="{x - 4:.0f}" y="{y + 16:.0f}" class="m">{day.strftime("%b")}</text>')
    pin = ""
    if best_top:
        bx, by = best_top
        pin = (f'<g class="pin"><line x1="{bx:.0f}" y1="{by - 4:.0f}" x2="{bx:.0f}" y2="{by - 30:.0f}" stroke="{GREEN}" stroke-dasharray="2 3"/>'
               f'<circle cx="{bx:.0f}" cy="{by - 3:.0f}" r="2.5" fill="{GREEN}"/>'
               f'<text x="{bx - 8:.0f}" y="{by - 35:.0f}" class="p" text-anchor="end">best day · {s["best"]["count"]} on {dt.date.fromisoformat(s["best"]["date"]).strftime("%d %b")}</text></g>')

    # top-right weekday cadence mini-panel (fills empty quadrant with real 365d distribution)
    wd_names = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"]
    wd_max = max(wd_totals) or 1
    peak_wd = wd_names[wd_totals.index(wd_max)]
    cx0, cy0, cw_box, ch_box = 618, 50, 218, 88
    cadence = [
        f'<rect x="{cx0}" y="{cy0}" width="{cw_box}" height="{ch_box}" rx="8" fill="#161b22" stroke="#21262d"/>',
        f'<text x="{cx0 + 12}" y="{cy0 + 17}" class="cl">WEEKDAY CADENCE</text>',
        f'<text x="{cx0 + cw_box - 12}" y="{cy0 + 17}" class="p" text-anchor="end">peak: {peak_wd}</text>',
    ]
    bar_base = cy0 + ch_box - 19
    bar_max_h = 38
    for i, val in enumerate(wd_totals):
        bh = max(3, val / wd_max * bar_max_h)
        bx_i = cx0 + 16 + i * 27.5
        fill = GREEN if val == wd_max else "#26a641" if val > wd_max * 0.65 else "#006d32"
        delay = "" if STATIC else f' style="animation-delay:{800 + i * 70}ms"'
        cadence.append(
            f'<rect class="cb"{delay} x="{bx_i:.1f}" y="{bar_base - bh:.1f}" width="18" height="{bh:.1f}" rx="2.5" fill="{fill}"/>'
            f'<text x="{bx_i + 9:.1f}" y="{bar_base + 12}" class="m" text-anchor="middle">{wd_names[i][0]}</text>'
        )

    legend = "".join(f'<rect x="{24 + i * 15}" y="{h - 32}" width="11" height="11" rx="2" fill="{c}"/>' for i, c in enumerate(PALETTE))
    body = (chrome(W, "skyline --365d")
            + f'<text x="24" y="74" class="t">{s["total"]:,}</text>'
            + f'<text x="24" y="94" class="m">contributions in the last year</text>'
            + f'<text x="24" y="112" class="m">tallest towers = busiest days</text>'
            + "".join(cadence)
            + "".join(out) + "".join(months) + pin + legend
            + f'<text x="{24 + 5 * 15 + 6}" y="{h - 23}" class="m">less → more</text>')
    style = f""".t{{font-size:26px;font-weight:700;fill:{TEXT}}}.m{{font-size:10px;fill:{MUTED}}}.cl{{font-size:9.5px;fill:{MUTED};letter-spacing:.08em}}.p{{font-size:10.5px;font-weight:600;fill:{GREEN}}}{shades}""" + motion(f"""
.b{{animation:lift .6s cubic-bezier(.2,.8,.2,1) both}}
@keyframes lift{{from{{transform:translateY(16px);opacity:0}}to{{transform:none;opacity:1}}}}
.cb{{animation:rise .65s cubic-bezier(.2,.8,.2,1) both;transform-box:fill-box;transform-origin:50% 100%}}
.pin{{animation:fade .5s 1.6s both}}
@keyframes rise{{from{{transform:scaleY(0);opacity:0}}to{{transform:none;opacity:1}}}}
@keyframes fade{{from{{opacity:0}}to{{opacity:1}}}}
@media (prefers-reduced-motion:reduce){{.b,.cb,.pin{{animation:none}}}}""")
    return frame(W, h, body, style, f"{s['total']} contributions in the last year as a 3D skyline")


# ---------- project cards ----------
def ago(iso):
    days = (dt.datetime.now(dt.timezone.utc) - dt.datetime.fromisoformat(iso.replace("Z", "+00:00"))).days
    return "today" if days < 1 else f"{days}d ago" if days < 31 else f"{days // 30}mo ago" if days < 365 else f"{days // 365}y ago"


def project_card(repo, title, pitch, link, tag, info, weeks, commits, first, last):
    w, h = 425, 196
    lang = info.get("language") or "—"
    lc = LANG_COLORS.get(lang, MUTED)
    host = (link or "").replace("https://", "").replace("http://", "").rstrip("/")
    desc = "".join(f'<text x="22" y="{86 + i * 18}" class="d">{esc(l)}</text>' for i, l in enumerate(textwrap.wrap(pitch, 52)[:2]))
    # commit sparkline
    top = max(weeks) or 1
    sx, sy, sw, sh = 22, 162, w - 44, 26
    pts = [(sx + i * sw / (len(weeks) - 1), sy - v / top * sh) for i, v in enumerate(weeks)]
    line = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
    area = f"{sx},{sy} {line} {sx + sw},{sy}"
    if first:
        f_m, l_m = f"{first:%b %Y}", f"{last:%b %Y}"
        period = f_m if f_m == l_m else f"{f_m} – {l_m}"
    else:
        period = "no commits yet"
    commit_lbl = f'{commits}{"+" if commits >= 500 else ""} commit{"" if commits == 1 else "s"}'
    stars = f" · ★ {info['stargazers_count']}" if info.get("stargazers_count") else ""
    end_x, end_y = pts[-1]
    if host:
        link_txt = f"↗ {esc(host)}"
        dot_x = w - 22 - len(host) * 6.1 - 22
        status_dot = f'<circle class="dot" cx="{dot_x:.1f}" cy="24.5" r="2.8" fill="{GREEN}"/>'
    else:
        link_txt = "↗ source"
        status_dot = f'<circle cx="{w - 80}" cy="24.5" r="2.8" fill="none" stroke="{MUTED}" stroke-width="1.2"/>'
    tag_w = len(tag) * 5.8 + 14
    tag_x = w - 22 - tag_w
    tag_el = (
        f'<rect x="{tag_x:.0f}" y="{h - 29}" width="{tag_w:.0f}" height="17" rx="8.5" fill="#161b22" stroke="{LINE}"/>'
        f'<text x="{tag_x + tag_w / 2:.0f}" y="{h - 17.5}" class="tg" text-anchor="middle">{esc(tag)}</text>'
    )
    body = (f'<text x="22" y="28" class="r"><tspan fill="{GREEN}">~/</tspan>{esc(repo)}</text>'
            f'{status_dot}<text x="{w - 22}" y="28" class="l" text-anchor="end">{link_txt}</text>'
            f'<line x1="22" y1="38" x2="{w - 22}" y2="38" stroke="#1b222c"/>'
            f'<text x="22" y="62" class="t">{esc(title)}</text>{desc}'
            f'<text x="{w - 22}" y="{sy - sh - 8}" class="m" text-anchor="end">{commit_lbl} · {period}</text>'
            f'<line x1="{sx}" y1="{sy}" x2="{sx + sw}" y2="{sy}" stroke="#21262d"/>'
            f'<polygon class="a" points="{area}" fill="{GREEN}" fill-opacity=".12"/>'
            f'<polyline class="s" points="{line}" fill="none" stroke="{GREEN}" stroke-width="1.6" stroke-linejoin="round" pathLength="1"/>'
            f'<circle class="a" cx="{end_x:.1f}" cy="{end_y:.1f}" r="2.5" fill="{GREEN}"/>'
            f'<circle cx="27" cy="{h - 20}" r="5" fill="{lc}"/>'
            f'<text x="38" y="{h - 16}" class="m">{esc(lang)} · {ago(last.isoformat() if last else info["pushed_at"])}{stars}</text>'
            f'{tag_el}')
    style = f""".r{{font-size:11px;fill:{MUTED}}}.t{{font-size:18px;font-weight:700;fill:{TEXT}}}.d{{font-size:12px;fill:#9da7b3}}.m{{font-size:10px;fill:{MUTED}}}.l{{font-size:10px;font-weight:600;fill:{GREEN}}}.tg{{font-size:8.5px;font-weight:600;fill:{MUTED};letter-spacing:.07em}}""" + motion("""
.s{stroke-dasharray:1;animation:draw 1.6s .3s cubic-bezier(.4,0,.2,1) both}
.a{animation:fade 1s 1.2s both}
.dot{animation:blink 2.4s ease-in-out 3}
@keyframes draw{from{stroke-dashoffset:1}to{stroke-dashoffset:0}}
@keyframes fade{from{opacity:0}to{opacity:1}}
@keyframes blink{50%{opacity:.3}}
@media (prefers-reduced-motion:reduce){.s,.a,.dot{animation:none}}""")
    return frame(w, h, body, style, f"{title}: {pitch}")


# ---------- live git log --oneline ----------
def fetch_recent_commits(own_repos, limit=4):
    """Fetch recent public non-profile-art commits via Events API, falling back to latest pushed repos."""
    items = []
    seen = set()
    try:
        events = api(f"users/{USER}/events/public?per_page=40") or []
        for ev in events:
            if ev.get("type") != "PushEvent":
                continue
            repo_full = ev.get("repo", {}).get("name", "")
            repo = repo_full.split("/")[-1]
            if not repo or repo == USER:
                continue
            created = ev.get("created_at", "")
            commits = ev.get("payload", {}).get("commits") or []
            for c in reversed(commits):
                sha = (c.get("sha") or "")[:7]
                msg = (c.get("message") or "").splitlines()[0].strip()
                if not sha or not msg or sha in seen:
                    continue
                seen.add(sha)
                items.append((sha, repo, msg, created))
                if len(items) >= limit:
                    return items
    except Exception:
        pass

    # Fallback: pull head commit from most recently pushed non-fork repos
    if len(items) < limit:
        ranked = sorted(own_repos, key=lambda r: r.get("pushed_at", ""), reverse=True)
        for r in ranked:
            if len(items) >= limit:
                break
            rname = r["name"]
            if rname == USER:
                continue
            try:
                batch = api(f"repos/{USER}/{rname}/commits?per_page=2") or []
                for c in batch:
                    sha = (c.get("sha") or "")[:7]
                    msg = (c.get("commit", {}).get("message") or "").splitlines()[0].strip()
                    when = c.get("commit", {}).get("author", {}).get("date") or r.get("pushed_at", "")
                    if sha and msg and sha not in seen:
                        seen.add(sha)
                        items.append((sha, rname, msg, when))
                        break
            except Exception:
                continue
    return items[:limit]


def recent_log(items):
    row_h = 34
    h = 54 + max(1, len(items)) * row_h + 10
    rows = []
    for i, (sha, repo, msg, when) in enumerate(items):
        y = 66 + i * row_h
        delay = "" if STATIC else f' style="animation-delay:{180 + i * 110}ms"'
        r_lbl = repo if len(repo) <= 18 else repo[:16] + "…"
        rw = len(r_lbl) * 6.3 + 14
        msg_x = 92 + rw + 12
        max_chars = max(24, int((W - 92 - msg_x) / 6.8))
        short_msg = msg if len(msg) <= max_chars else msg[:max_chars - 1].rstrip() + "…"
        sep = f'<line x1="24" y1="{y + 14}" x2="{W - 24}" y2="{y + 14}" stroke="#161b22"/>' if i < len(items) - 1 else ""
        rows.append(
            f'<g class="row"{delay}>'
            f'<text x="24" y="{y}" class="sha">{esc(sha)}</text>'
            f'<rect x="86" y="{y - 13}" width="{rw:.0f}" height="18" rx="9" fill="#161b22" stroke="{LINE}"/>'
            f'<text x="{86 + rw / 2:.0f}" y="{y - 1}" class="rp" text-anchor="middle">{esc(r_lbl)}</text>'
            f'<text x="{msg_x:.0f}" y="{y}" class="ms">{esc(short_msg)}</text>'
            f'<text x="{W - 24}" y="{y}" class="tm" text-anchor="end">{esc(ago(when)) if when else ""}</text>'
            f'{sep}</g>'
        )
    body = chrome(W, f"git log --oneline -n {len(items)}") + "".join(rows)
    style = f""".sha{{font-size:11.5px;font-weight:700;fill:{GREEN}}}.rp{{font-size:10px;fill:#9da7b3}}.ms{{font-size:11.5px;fill:{TEXT}}}.tm{{font-size:10px;fill:{MUTED}}}""" + motion("""
.row{animation:in .5s cubic-bezier(.2,.8,.2,1) both}
@keyframes in{from{opacity:0;transform:translateX(-8px)}to{opacity:1;transform:none}}
@media (prefers-reduced-motion:reduce){.row{animation:none}}""")
    return frame(W, h, body, style, "Recent commits across public repositories")


# ---------- stack ----------
def stack(langs, repo_count):
    h = 312
    total = sum(langs.values()) or 1
    top = sorted(langs.items(), key=lambda kv: -kv[1])[:7]
    parts = [chrome(W, "cat ~/stack"), f'<text x="24" y="62" class="h">languages · share of code across {repo_count} repos</text>']
    for i, (name, n) in enumerate(top):
        y = 86 + i * 32
        pct = n / total * 100
        bw = max(3, pct / 100 * 276)
        c = LANG_COLORS.get(name, MUTED)
        delay = "" if STATIC else f' style="animation-delay:{200 + i * 110}ms"'
        parts.append(f'<text x="24" y="{y + 10}" class="n">{esc(name)}</text>'
                     f'<rect x="114" y="{y}" width="276" height="12" rx="6" fill="#161b22"/>'
                     f'<rect class="bar"{delay} x="114" y="{y}" width="{bw:.1f}" height="12" rx="6" fill="{c}"/>'
                     f'<text x="400" y="{y + 10}" class="v">{pct:.1f}%</text>')
    parts.append(f'<line x1="454" y1="50" x2="454" y2="{h - 20}" stroke="#21262d"/>')
    y = 62
    for gi, (group, items) in enumerate(TOOLS):
        parts.append(f'<text x="476" y="{y}" class="h">{esc(group)}</text>')
        x = 476
        y += 8
        for j, t in enumerate(items):
            cw = len(t) * 6.4 + 14
            if x + cw > W - 18:
                x, y = 476, y + 24
            delay = "" if STATIC else f' style="animation-delay:{300 + gi * 140 + j * 50}ms"'
            parts.append(f'<g class="chip"{delay}><rect x="{x:.0f}" y="{y}" width="{cw:.0f}" height="20" rx="10" fill="#161b22" stroke="{LINE}"/>'
                         f'<text x="{x + cw / 2:.0f}" y="{y + 14}" class="c" text-anchor="middle">{esc(t)}</text></g>')
            x += cw + 5
        y += 38
    style = f""".h{{font-size:10px;fill:{MUTED};text-transform:uppercase;letter-spacing:.08em}}.n{{font-size:12px;fill:{TEXT}}}.v{{font-size:11px;fill:{MUTED}}}.c{{font-size:11px;fill:#c9d1d9}}""" + motion("""
.bar{animation:grow 1s cubic-bezier(.2,.8,.2,1) both;transform-box:fill-box;transform-origin:0 50%}
.chip{animation:pop .45s cubic-bezier(.2,.8,.2,1) both;transform-box:fill-box;transform-origin:center}
@keyframes grow{from{transform:scaleX(0)}to{transform:none}}
@keyframes pop{from{opacity:0;transform:scale(.7)}to{opacity:1;transform:none}}
@media (prefers-reduced-motion:reduce){.bar,.chip{animation:none}}""")
    return frame(W, max(h, y - 4), "".join(parts), style, "Languages by share of code, and the tools I use")


# ---------- journey ----------
def journey():
    top, step = 68, 62
    h = top + len(JOURNEY) * step - 10
    items = []
    for i, (when, title, org, note, kind) in enumerate(JOURNEY):
        y = top + i * step
        now = i == 0
        delay = "" if STATIC else f' style="animation-delay:{300 + i * 220}ms"'
        dot = (f'<circle class="pulse" cx="150" cy="{y}" r="9" fill="{GREEN}" fill-opacity=".25"/>' if now else "") + \
              f'<circle cx="150" cy="{y}" r="5" fill="{GREEN if now else BG}" stroke="{GREEN}" stroke-width="2"/>'
        is_work = kind == "work"
        b_bg = "#0e4429" if is_work else "#161b22"
        b_st = "#238636" if is_work else LINE
        b_fg = GREEN if is_work else MUTED
        badge = (f'<rect x="{W - 68}" y="{y - 10}" width="44" height="18" rx="9" fill="{b_bg}" stroke="{b_st}"/>'
                 f'<text x="{W - 46}" y="{y + 2}" class="b" fill="{b_fg}" text-anchor="middle">{kind.upper()}</text>')
        items.append(f'<g class="it"{delay}>{dot}'
                     f'<text x="128" y="{y + 4}" class="w" text-anchor="end">{esc(when)}</text>'
                     f'<text x="176" y="{y + 1}" class="t">{esc(title)}</text>'
                     f'<text x="176" y="{y + 21}" class="o"><tspan fill="{GREEN}">{esc(org)}</tspan> · {esc(note)}</text>{badge}</g>')
    body = (chrome(W, "history")
            + f'<line class="ln" x1="150" y1="{top}" x2="150" y2="{top + (len(JOURNEY) - 1) * step}" stroke="{LINE}" stroke-width="2" pathLength="1"/>'
            + "".join(items))
    style = f""".w{{font-size:11px;font-weight:600;fill:{MUTED}}}.t{{font-size:14px;font-weight:700;fill:{TEXT}}}.o{{font-size:11px;fill:#9da7b3}}.b{{font-size:9px;font-weight:600;letter-spacing:.08em}}""" + motion("""
.ln{stroke-dasharray:1;animation:draw 1.2s .1s ease-out both}
.it{animation:in .6s cubic-bezier(.2,.8,.2,1) both}
.pulse{animation:pulse 1.8s ease-in-out 3;transform-box:fill-box;transform-origin:center}
@keyframes draw{from{stroke-dashoffset:1}to{stroke-dashoffset:0}}
@keyframes in{from{opacity:0;transform:translateX(-10px)}to{opacity:1;transform:none}}
@keyframes pulse{50%{transform:scale(1.7);opacity:.2}}
@media (prefers-reduced-motion:reduce){.ln,.it,.pulse{animation:none}}""")
    return frame(W, h, body, style, "Experience and education")


def commit_history(repo, bins=40):
    """Commits (only my own in a NOT_MY_CODE repo) bucketed over the repo's life (first to last commit), plus the first and last dates."""
    dates = []
    try:
        for page in range(1, 6):
            batch = api(f"repos/{USER}/{repo}/commits?per_page=100&page={page}") or []
            dates += [dt.datetime.fromisoformat(c["commit"]["author"]["date"].replace("Z", "+00:00")) for c in batch
                      if repo not in NOT_MY_CODE or (c["author"] or {}).get("login") == USER]
            if len(batch) < 100:
                break
    except urllib.error.HTTPError as e:  # an empty repo answers 409
        if e.code != 409:
            raise
    if not dates:
        return [0] * bins, 0, None, None
    first, last = min(dates), max(dates)
    span = max((last - first).total_seconds(), 1)
    counts = [0] * bins
    for d in dates:
        counts[min(bins - 1, int((d - first).total_seconds() / span * bins))] += 1
    return counts, len(dates), first, last


def write(name, text):
    path = os.path.join(ROOT, name)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write(text)


def main():
    days = fetch_days()
    write("spotlight.svg", spotlight())
    write("skyline.svg", skyline(days, stats(days)))
    repos = {r["name"]: r for r in api(f"users/{USER}/repos?per_page=100&type=owner")}
    own = [r for r in repos.values() if not r["fork"] and r["name"] != USER]
    f = repos[FEATURED["repo"]]
    write("obsidra.svg", featured(f, api(f"repos/{USER}/{f['name']}/releases?per_page=100") or [],
                                  f["stargazers_count"] >= max(r["stargazers_count"] for r in own)))
    mine = [r for r in own if r["name"] not in NOT_MY_CODE]
    langs = {}
    cards = [p for p in PROJECTS if p[0] in repos]  # a renamed or private repo drops out
    with ThreadPoolExecutor(8) as pool:
        per_repo = pool.map(lambda r: api(f"repos/{USER}/{r['name']}/languages") or {}, mine)
        histories = pool.map(lambda p: commit_history(p[0]), cards)
    for shares in per_repo:
        for k, v in shares.items():
            langs[k] = langs.get(k, 0) + v
    write("stack.svg", stack(langs, len(mine)))
    for (repo, title, pitch, link, tag), history in zip(cards, histories):
        write(f"projects/{repo}.svg", project_card(repo, title, pitch, link, tag, repos[repo], *history))
    write("recent.svg", recent_log(fetch_recent_commits(own, limit=4)))
    write("journey.svg", journey())
    print(f"obsidra, spotlight, skyline, {len(cards)} cards, recent, stack ({len(mine)} repos), journey")


if __name__ == "__main__":
    assert shade("#808080", .5) == "#404040"
    assert ago(dt.datetime.now(dt.timezone.utc).isoformat()) == "today"
    main()
