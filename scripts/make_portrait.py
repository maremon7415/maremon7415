"""Turn a photo on a plain light background into an animated color-graded ASCII-art SVG.

Run once per photo (needs Pillow): python3 scripts/make_portrait.py photo.jpg
Writes portrait.svg. STATIC=1 writes a frame without animation.
"""
import os
import sys
from collections import deque

from PIL import Image, ImageEnhance, ImageFilter

COLS, ROWS = 96, 56
W, H = 370, 380
FONT_SIZE = 5.8
CW = FONT_SIZE * 0.60  # monospace character advance (~3.48px)
LH = 5.9               # 56 * 5.9 = 330.4px vs 96 * 3.48 = 334.1px (~1:1 aspect ratio)
OX = (W - COLS * CW) / 2.0
OY = 42.0
RAMP = ":=+*#%@"       # dark-to-bright character density for dark background
STATIC = os.environ.get("STATIC") == "1"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FONT = "'JetBrains Mono','Fira Code',ui-monospace,SFMono-Regular,Menlo,Consolas,monospace"


def subject_mask(rgb):
    """Flood-fill the near-white background from the border and erode 2px to strip JPEG halo."""
    gray = rgb.convert("L")
    w, h = gray.size
    px = gray.load()
    bg = [[False] * w for _ in range(h)]
    todo = deque((x, y) for x in range(w) for y in (0, h - 1)) + deque((x, y) for y in range(h) for x in (0, w - 1))
    while todo:
        x, y = todo.popleft()
        if 0 <= x < w and 0 <= y < h and not bg[y][x] and px[x, y] > 218:
            bg[y][x] = True
            todo.extend(((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)))
    m = Image.new("L", (w, h), 255)
    mp = m.load()
    for y in range(h):
        for x in range(w):
            if bg[y][x]:
                mp[x, y] = 0
    return m.filter(ImageFilter.MinFilter(5))


def ascii_rows(photo):
    img = Image.open(photo).convert("RGB")
    side = min(img.size)
    left = (img.width - side) // 2
    pad = int(side * 0.03)
    img = img.crop((left + pad, pad, left + side - pad, side)).resize((360, 360), Image.LANCZOS)

    mask = subject_mask(img)
    proc = ImageEnhance.Contrast(img).enhance(1.16)
    proc = proc.filter(ImageFilter.UnsharpMask(radius=2.0, percent=155, threshold=2))

    # Fill background with panel color before downsampling so Lanczos never bleeds white edges
    p_px = proc.load()
    m_px = mask.load()
    for y in range(360):
        for x in range(360):
            if m_px[x, y] == 0:
                p_px[x, y] = (13, 17, 23)

    small_rgb = proc.resize((COLS, ROWS), Image.LANCZOS)
    small_mask = mask.resize((COLS, ROWS), Image.LANCZOS)
    px = small_rgb.load()
    mp = small_mask.load()

    rows = []
    for y in range(ROWS):
        fade = (ROWS - y) / 4.0 if y >= ROWS - 3 else 1.0
        cells = []
        for x in range(COLS):
            if mp[x, y] < 128:
                cells.append((None, " "))
                continue
            r, g, b = px[x, y]
            lum = 0.299 * r + 0.587 * g + 0.114 * b
            # Subtle 10% desaturation to harmonize with GitHub dark mode
            r_c = r * 0.90 + lum * 0.10
            g_c = g * 0.90 + lum * 0.10
            b_c = b * 0.90 + lum * 0.10
            # Lift dark floor so black hair & blazer stay crisp and dimensional on #0d1117
            r_c = 46 + (r_c / 255.0) ** 0.94 * 202
            g_c = 52 + (g_c / 255.0) ** 0.94 * 196
            b_c = 62 + (b_c / 255.0) ** 0.94 * 188
            # Soft bottom fade into #0d1117
            r_c = int(13 + (r_c - 13) * fade)
            g_c = int(17 + (g_c - 17) * fade)
            b_c = int(23 + (b_c - 23) * fade)
            rq = max(0, min(255, (r_c // 12) * 12))
            gq = max(0, min(255, (g_c // 12) * 12))
            bq = max(0, min(255, (b_c // 12) * 12))
            col = f"#{rq:02x}{gq:02x}{bq:02x}"
            idx = min(len(RAMP) - 1, max(0, int((lum / 255.0) * (len(RAMP) - 1) + 0.5)))
            cells.append((col, RAMP[idx]))
        rows.append(cells)
    return rows


def svg(rows):
    clips, texts = [], []
    for i, cells in enumerate(rows):
        first = next((j for j, (c, _) in enumerate(cells) if c is not None), None)
        if first is None:
            continue
        last = max(j for j, (c, _) in enumerate(cells) if c is not None)
        sliced = cells[first:last + 1]

        runs = []
        cur_col, cur_txt = sliced[0][0], [sliced[0][1]]
        for col, ch in sliced[1:]:
            if col == cur_col:
                cur_txt.append(ch)
            else:
                runs.append((cur_col, "".join(cur_txt)))
                cur_col, cur_txt = col, [ch]
        runs.append((cur_col, "".join(cur_txt)))

        spans = []
        for col, txt in runs:
            esc = txt.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            spans.append(esc if col is None else f'<tspan fill="{col}">{esc}</tspan>')

        xx = OX + first * CW
        yy = OY + (i + 1) * LH
        if STATIC:
            texts.append(f'<text x="{xx:.1f}" y="{yy:.1f}" xml:space="preserve">{"".join(spans)}</text>')
            continue
        clips.append(
            f'<clipPath id="r{i}"><rect x="0" y="{yy - LH:.1f}" width="0" height="{LH + 1:.1f}">'
            f'<animate attributeName="width" from="0" to="{W}" dur=".45s" begin="{0.18 + i * 0.036:.2f}s" fill="freeze"/></rect></clipPath>'
        )
        texts.append(f'<text clip-path="url(#r{i})" x="{xx:.1f}" y="{yy:.1f}" xml:space="preserve">{"".join(spans)}</text>')

    done = 0.18 + len(rows) * 0.036 + 0.5
    shine = "" if STATIC else f"""
<mask id="band"><rect x="-120" y="38" width="120" height="{H - 38}" fill="url(#bandg)">
<animateTransform attributeName="transform" type="translate" values="0 0;{W + 240} 0;{W + 240} 0" keyTimes="0;.45;1" dur="6.5s" begin="{done:.1f}s" repeatCount="indefinite"/></rect></mask>
<linearGradient id="bandg"><stop offset="0" stop-color="#fff" stop-opacity="0"/><stop offset=".5" stop-color="#fff" stop-opacity=".45"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>"""
    glow = "" if STATIC else f'<rect x="1" y="38" width="{W - 2}" height="{H - 39}" rx="9" fill="#39d353" fill-opacity=".10" mask="url(#band)"/>'
    dots = (
        f'<circle cx="{W - 44}" cy="22" r="3.5" fill="#ff5f56" opacity=".65"/>'
        f'<circle cx="{W - 32}" cy="22" r="3.5" fill="#ffbd2e" opacity=".65"/>'
        f'<circle cx="{W - 20}" cy="22" r="3.5" fill="#27c93f" opacity=".65"/>'
        f'<line x1="1" y1="36" x2="{W - 1}" y2="36" stroke="#1b222c"/>'
    )
    return f"""<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="ASCII-art portrait of MD. Emon Miah">
<defs>{"".join(clips)}{shine}</defs>
<style>
.a{{font:{FONT_SIZE}px {FONT};white-space:pre;font-variant-ligatures:none;font-feature-settings:"liga" 0,"calt" 0}}
.h{{font:600 12px {FONT};fill:#7d8590}}
</style>
<rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="10" fill="#0d1117" stroke="#30363d"/>
<text x="20" y="25" class="h"><tspan fill="#39d353">maremon7415</tspan> ~ % portrait</text>
{dots}
<g id="art" class="a">{"".join(texts)}</g>
{glow}
</svg>
"""


if __name__ == "__main__":
    rows = ascii_rows(sys.argv[1])
    ink = sum(c is not None for r in rows for c, _ in r)
    assert ink > COLS * ROWS // 5, "background removal ate the subject"
    with open(os.path.join(ROOT, "portrait.svg"), "w") as f:
        f.write(svg(rows))
    print("\n".join("".join(ch for _, ch in r) for r in rows[::3]))
