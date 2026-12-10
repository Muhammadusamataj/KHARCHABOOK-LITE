"""Shape text with HarfBuzz and write its outlines as SVG path data (JSON).

usage: python text2path.py <out.json>
Each entry: {"d": path in font units, flipped so y grows down, "bbox": [x0,y0,x1,y1], "upm": units}.
"""
import json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, 'pylib'))
import uharfbuzz as hb
from fontTools.ttLib import TTFont
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.boundsPen import BoundsPen

FONTS = os.path.join(HERE, 'fonts')
JOBS = {
    'ur':  ('NotoNastaliqUrdu-Bold.ttf', 'دیوانِ حساب', {}),
    'dal': ('NotoNastaliqUrdu-Bold.ttf', 'د', {}),
    'en_a': ('InterDisplay-Bold.ttf', 'Diwan', {}),
    'en_b': ('InterDisplay-SemiBold.ttf', '-e-', {}),
    'en_c': ('InterDisplay-Bold.ttf', 'Hisaab', {}),
    'tag': ('InterDisplay-SemiBold.ttf', 'Ghar, dukaan aur tameer ka pakka hisaab', {}),
}


def shape(fontfile, text):
    path = os.path.join(FONTS, fontfile)
    blob = hb.Blob.from_file_path(path)
    face = hb.Face(blob)
    font = hb.Font(face)
    buf = hb.Buffer()
    buf.add_str(text)
    buf.guess_segment_properties()
    hb.shape(font, buf, {'kern': True, 'liga': True})
    tt = TTFont(path)
    gs = tt.getGlyphSet()
    order = tt.getGlyphOrder()
    pen = SVGPathPen(gs)
    bounds = BoundsPen(gs)
    x = y = 0
    for info, pos in zip(buf.glyph_infos, buf.glyph_positions):
        name = order[info.codepoint]
        # flip y (font y-up -> svg y-down)
        t = (1, 0, 0, -1, x + pos.x_offset, -(y + pos.y_offset))
        gs[name].draw(TransformPen(pen, t))
        gs[name].draw(TransformPen(bounds, t))
        x += pos.x_advance
        y += pos.y_advance
    return {'d': pen.getCommands(), 'bbox': list(bounds.bounds), 'advance': x,
            'upm': tt['head'].unitsPerEm}


out = {k: shape(f, t) for k, (f, t, _) in JOBS.items()}
with open(sys.argv[1], 'w', encoding='utf-8') as fh:
    json.dump(out, fh)
for k, v in out.items():
    print(k, v['bbox'], v['advance'], len(v['d']))
