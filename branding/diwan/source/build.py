"""Build the Diwan-e-Hisaab "Mohr" logo set as SVG files plus a preview page.

usage: python -I build.py   (reads glyphs.json from text2path.py)
Writes final/svg/*.svg, final/preview.html and final/render-jobs.json (for render.cjs).
"""
import json, os

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'final')
SVG = os.path.join(OUT, 'svg')
os.makedirs(SVG, exist_ok=True)
G = json.load(open(os.path.join(HERE, 'glyphs.json'), encoding='utf-8'))

GREEN_A, GREEN_B, GREEN = '#14906b', '#0a5a43', '#12805f'
GOLD, INK, WHITE = '#c9a227', '#13201b', '#ffffff'
DARK_GREEN_TEXT = '#2dd4a8'

GRAD = (f'<linearGradient id="g" x1="0" y1="0" x2="1" y2="1">'
        f'<stop offset="0" stop-color="{GREEN_A}"/><stop offset="1" stop-color="{GREEN_B}"/></linearGradient>')


def glyph(key, cx, cy, height, fill, anchor='center'):
    """Place a shaped text run so its ink box has the given height, centred on (cx, cy)."""
    g = G[key]
    x0, y0, x1, y1 = g['bbox']
    s = height / (y1 - y0)
    w = (x1 - x0) * s
    if anchor == 'center':
        tx = cx - w / 2 - x0 * s
    elif anchor == 'left':
        tx = cx - x0 * s
    else:  # right
        tx = cx - w - x0 * s
    ty = cy - height / 2 - y0 * s
    return (f'<path transform="translate({tx:.2f} {ty:.2f}) scale({s:.5f})" fill="{fill}" d="{g["d"]}"/>', w)


def run(key, x, baseline, scale, fill):
    """Place a text run by its baseline and a font-unit scale; returns (svg, advance)."""
    g = G[key]
    return (f'<path transform="translate({x:.2f} {baseline:.2f}) scale({scale:.5f})" fill="{fill}" d="{g["d"]}"/>',
            g['advance'] * scale)


def doc(view, body, w=None, h=None):
    size = f' width="{w}" height="{h}"' if w else ''
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{view}"{size}>'
            f'<defs>{GRAD}</defs>{body}</svg>\n')


DAL_H = 46  # ink height of the letter inside the seal (128 grid)


def seal(dal_fill=WHITE):
    """The full seal on the 128 grid: tile, white ring, gold ring, Nastaliq dal."""
    d, _ = glyph('dal', 62.5, 63, DAL_H, dal_fill)
    return ('<rect x="4" y="4" width="120" height="120" rx="28" fill="url(#g)"/>'
            '<rect x="22" y="22" width="84" height="84" rx="15" fill="none" stroke="#fff" stroke-width="4.5"/>'
            f'<rect x="30.5" y="30.5" width="67" height="67" rx="9.5" fill="none" stroke="{GOLD}" stroke-width="2.5"/>'
            + d)


def seal_small():
    """16-32 px: one thick ring and a bigger letter; the gold ring turns to mush at this size."""
    d, _ = glyph('dal', 64, 63, 60, WHITE)
    return ('<rect x="4" y="4" width="120" height="120" rx="28" fill="url(#g)"/>'
            '<rect x="19" y="19" width="90" height="90" rx="17" fill="none" stroke="#fff" stroke-width="8"/>'
            + d)


def seal_tiny():
    """16-20 px: tile and letter only."""
    d, _ = glyph('dal', 63, 63, 84, WHITE)
    return '<rect x="4" y="4" width="120" height="120" rx="28" fill="url(#g)"/>' + d


def seal_mono(fill):
    """One colour (print, stamps, Android themed icon)."""
    d, _ = glyph('dal', 62.5, 63, DAL_H, fill)
    return (f'<rect x="22" y="22" width="84" height="84" rx="15" fill="none" stroke="{fill}" stroke-width="4.5"/>'
            f'<rect x="30.5" y="30.5" width="67" height="67" rx="9.5" fill="none" stroke="{fill}" stroke-width="2.5"/>'
            + d)


def adaptive_fg(color_rings=True):
    """Android adaptive foreground, 108 grid; everything inside the 66 dp safe circle."""
    k = 46 / 84  # white ring 84 -> 46 (corners stay inside the 66 dp safe circle)
    d, _ = glyph('dal', 53.2, 53.5, DAL_H * k, WHITE if color_rings else '#000')
    w = WHITE if color_rings else '#000'
    gold = GOLD if color_rings else '#000'
    return (f'<rect x="31" y="31" width="46" height="46" rx="9" fill="none" stroke="{w}" stroke-width="2.7"/>'
            f'<rect x="35.6" y="35.6" width="36.8" height="36.8" rx="5.5" fill="none" stroke="{gold}" stroke-width="1.5"/>'
            + d)


def wordmark(dark=False):
    """Horizontal lock-up: seal + Diwan-e-Hisaab + Urdu name, right-aligned."""
    ink = WHITE if dark else INK
    accent = DARK_GREEN_TEXT if dark else GREEN
    sub = '#a1a1a6' if dark else '#5f6b66'
    s = 0.0275                     # Inter: cap height 1490 u -> 41 px
    x = 152
    a, wa = run('en_a', x, 66, s, ink)
    b, wb = run('en_b', x + wa, 66, s, accent)
    c, wc = run('en_c', x + wa + wb, 66, s, ink)
    right = x + wa + wb + wc
    ur, wu = glyph('ur', right, 98, 40, sub, anchor='right')
    width = round(right + 8)
    return doc(f'0 0 {width} 128', seal() + a + b + c + ur), width


def stacked(dark=False):
    """Stacked lock-up for splash screens and the store listing."""
    ink = WHITE if dark else INK
    accent = DARK_GREEN_TEXT if dark else GREEN
    sub = '#a1a1a6' if dark else '#5f6b66'
    s = 0.0275
    total = sum(G[k]['advance'] for k in ('en_a', 'en_b', 'en_c')) * s
    W = round(total + 40)
    x = (W - total) / 2
    a, wa = run('en_a', x, 196, s, ink)
    b, wb = run('en_b', x + wa, 196, s, accent)
    c, wc = run('en_c', x + wa + wb, 196, s, ink)
    ur, _ = glyph('ur', W / 2, 232, 42, sub)
    mark = f'<g transform="translate({(W - 128) / 2:.2f} 0)">{seal()}</g>'
    return doc(f'0 0 {W} 262', mark + a + b + c + ur), W


files = {
    'diwan-mark.svg': doc('0 0 128 128', seal()),
    'diwan-mark-small.svg': doc('0 0 128 128', seal_small()),
    'diwan-mark-tiny.svg': doc('0 0 128 128', seal_tiny()),
    'diwan-mark-mono-green.svg': doc('0 0 128 128', seal_mono(GREEN)),
    'diwan-mark-mono-black.svg': doc('0 0 128 128', seal_mono('#000')),
    'diwan-mark-mono-white.svg': doc('0 0 128 128', seal_mono(WHITE)),
    'android-adaptive-foreground.svg': doc('0 0 108 108', adaptive_fg()),
    'android-adaptive-background.svg': doc('0 0 108 108', '<rect width="108" height="108" fill="url(#g)"/>'),
    'android-adaptive-monochrome.svg': doc('0 0 108 108', adaptive_fg(False)),
    'android-round.svg': doc('0 0 128 128', '<circle cx="64" cy="64" r="60" fill="url(#g)"/>'
                             + seal()[seal().index('<rect x="22"'):].replace('x="22" y="22" width="84" height="84"', 'x="27" y="27" width="74" height="74"').replace('x="30.5" y="30.5" width="67" height="67"', 'x="34.5" y="34.5" width="59" height="59"')),
}
wm, wm_w = wordmark()
wmd, _ = wordmark(True)
st, st_w = stacked()
std, _ = stacked(True)
files.update({'diwan-wordmark.svg': wm, 'diwan-wordmark-dark.svg': wmd,
              'diwan-stacked.svg': st, 'diwan-stacked-dark.svg': std})
for name, body in files.items():
    open(os.path.join(SVG, name), 'w', encoding='utf-8').write(body)

# ---- raster jobs: [svg, png, width, height] ----
jobs = []
for px in (16, 20):
    jobs.append(['diwan-mark-tiny.svg', f'png/mark-{px}.png', px, px])
for px in (24, 32):
    jobs.append(['diwan-mark-small.svg', f'png/mark-{px}.png', px, px])
for px in (40, 48, 64, 96, 128, 180, 256, 512, 1024):
    jobs.append(['diwan-mark.svg', f'png/mark-{px}.png', px, px])
dens = {'mdpi': 1, 'hdpi': 1.5, 'xhdpi': 2, 'xxhdpi': 3, 'xxxhdpi': 4}
for d, k in dens.items():
    jobs.append(['diwan-mark.svg', f'android/mipmap-{d}/ic_launcher.png', round(48 * k), round(48 * k)])
    jobs.append(['android-round.svg', f'android/mipmap-{d}/ic_launcher_round.png', round(48 * k), round(48 * k)])
    for part in ('foreground', 'background', 'monochrome'):
        jobs.append([f'android-adaptive-{part}.svg', f'android/mipmap-{d}/ic_launcher_{part}.png', round(108 * k), round(108 * k)])
jobs.append(['diwan-mark.svg', 'android/play-store-512.png', 512, 512])
jobs.append(['diwan-wordmark.svg', 'pdf/report-header-wordmark.png', wm_w * 4, 512])
jobs.append(['diwan-mark.svg', 'pdf/report-mark-256.png', 256, 256])
jobs.append(['diwan-mark-mono-green.svg', 'pdf/watermark-mono-green-1024.png', 1024, 1024])
jobs.append(['diwan-stacked.svg', 'png/stacked-1x.png', st_w * 2, 524])
json.dump(jobs, open(os.path.join(OUT, 'render-jobs.json'), 'w'))

# ---- preview page ----
def img(n, w):
    return f'<img src="svg/{n}" style="width:{w}px">'

sizes = ''.join(f'<figure><img src="png/mark-{p}.png" width="{p}" height="{p}"><figcaption>{p}</figcaption></figure>'
                for p in (16, 20, 24, 32, 48, 64, 128))
zoom = ''.join(f'<figure><img src="png/mark-{p}.png" style="width:{p*4}px;image-rendering:pixelated"><figcaption>{p} px ×4</figcaption></figure>' for p in (16, 20, 24, 32))
android = ''.join(
    f'<figure><div class="ad {shape}" style="background-image:url(svg/android-adaptive-foreground.svg),url(svg/android-adaptive-background.svg)"></div><figcaption>{shape}</figcaption></figure>'
    for shape in ('circle', 'squircle', 'rounded', 'teardrop'))
html = f'''<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>Diwan-e-Hisaab — Mohr logo</title>
<style>
body{{margin:0;font-family:"Segoe UI",Arial,sans-serif;background:#f4f6f8;color:{INK};padding:32px 40px}}
h1{{margin:0 0 4px;font-size:24px}} h2{{font-size:15px;margin:0 0 14px;color:#5f6b66;font-weight:600}}
.card{{background:#fff;border-radius:18px;padding:22px 26px;margin:0 0 20px;box-shadow:0 1px 3px rgba(16,24,40,.06),0 4px 16px rgba(16,24,40,.06)}}
.row{{display:flex;gap:28px;align-items:end;flex-wrap:wrap}}
figure{{margin:0;text-align:center}} figcaption{{font-size:11px;color:#8a948f;margin-top:6px}}
.dark{{background:#111113}} .dark h2{{color:#a1a1a6}}
.ad{{width:96px;height:96px;background-size:150%,150%;background-position:center}}
.circle{{border-radius:50%}} .squircle{{border-radius:34%}} .rounded{{border-radius:18%}} .teardrop{{border-radius:50% 50% 50% 14%}}
.task{{display:flex;align-items:center;gap:8px;background:#202020;color:#fff;padding:8px 14px;border-radius:8px;font-size:12px;width:max-content}}
</style></head><body>
<h1>Diwan-e-Hisaab — Mohr (seal) logo</h1>
<p style="color:#5f6b66;margin:0 0 22px;font-size:14px">All text is outlines (Noto Nastaliq Urdu and Inter, both SIL Open Font License), so it looks the same on every PC.</p>
<div class="card"><h2>Mark</h2><div class="row">{img('diwan-mark.svg', 200)}{img('diwan-mark-mono-green.svg', 120)}{img('diwan-mark-mono-black.svg', 120)}</div></div>
<div class="card"><h2>Real sizes (16–32 px use the simplified mark)</h2><div class="row">{sizes}</div>
<div class="row" style="margin-top:18px"><div class="task"><img src="png/mark-16.png" width="16"> Diwan-e-Hisaab</div><div class="task"><img src="png/mark-24.png" width="24"> Diwan-e-Hisaab</div></div><div class="row" style="margin-top:18px">{zoom}</div></div>
<div class="card"><h2>Wordmark</h2>{img('diwan-wordmark.svg', 520)}<div style="height:18px"></div>{img('diwan-stacked.svg', 300)}</div>
<div class="card dark"><h2>On dark</h2>{img('diwan-wordmark-dark.svg', 520)}<div class="row" style="margin-top:18px">{img('diwan-mark-mono-white.svg', 96)}{img('diwan-stacked-dark.svg', 260)}</div></div>
<div class="card"><h2>Android adaptive icon in the launcher masks, plus legacy and round</h2><div class="row">{android}<figure>{img('diwan-mark.svg', 96)}<figcaption>legacy</figcaption></figure><figure>{img('android-round.svg', 96)}<figcaption>round</figcaption></figure></div></div>
</body></html>'''
open(os.path.join(OUT, 'preview.html'), 'w', encoding='utf-8').write(html)
print('wrote', len(files), 'svgs,', len(jobs), 'raster jobs; wordmark width', wm_w)
