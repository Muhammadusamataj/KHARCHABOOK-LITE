// 2.9.2: one clean, table-style PDF for everything the phone sends or saves (register, supplier hisaab, My Pages).
// A dark title band, summary boxes, real columns with the amounts right-aligned, wrapped text inside its own column,
// the column heads again on every page, and "Page 1 of 3" at the foot. Pure function (no Capacitor): tested on Windows.
// Standard Helvetica (no embedded font), so the file stays small; letters outside Latin-1 print as "?".

const A4 = { w: 595, h: 842 }, M = 36, TOP = A4.h - M, BOTTOM = 48;
// Helvetica / Helvetica-Bold advance widths (1/1000 em) for characters 32..126, from the standard font metrics.
const W_REG = [278,278,355,556,556,889,667,191,333,333,389,584,278,333,278,278,556,556,556,556,556,556,556,556,556,556,278,278,584,584,584,556,1015,667,667,722,722,667,611,778,722,278,500,667,556,833,722,778,667,778,722,667,611,722,667,944,667,667,611,278,278,278,469,556,333,556,556,500,556,556,278,556,556,222,222,500,222,833,556,556,556,556,333,500,278,556,500,722,500,500,500,334,260,334,584];
const W_BOLD = [278,333,474,556,556,889,722,238,333,333,389,584,278,333,278,278,556,556,556,556,556,556,556,556,556,556,333,333,584,584,584,611,975,722,722,722,722,667,611,778,722,278,556,722,611,833,722,778,667,778,722,667,611,722,667,944,667,667,611,333,278,333,584,556,333,556,611,556,611,556,333,611,611,278,278,556,278,889,611,611,611,611,389,556,333,611,556,778,556,556,500,389,280,389,584];
const C = { band: '0.106 0.149 0.231', ink: '0.11 0.13 0.16', muted: '0.42 0.45 0.50', line: '0.85 0.87 0.90', head: '0.925 0.937 0.953', zebra: '0.973 0.976 0.980', box: '0.957 0.965 0.976', white: '1 1 1' };

/** 2.9.2: the phone's language for PDF labels (titles, column heads, totals); the owner's data is not passed through it. */
let T = s => s;
export function setPdfTranslator(fn) { T = typeof fn === 'function' ? fn : (s => s); }

const ascii = s => String(s ?? '').replace(/[\r\n\t]+/g, ' ').replace(/[^\x20-\x7e]/g, '?');
const esc = s => ascii(s).replace(/\\/g, '\\\\').replace(/\(/g, '\\(').replace(/\)/g, '\\)');
export function textWidth(s, size, bold = false) {
  const t = bold ? W_BOLD : W_REG; let w = 0;
  for (const ch of ascii(s)) w += t[ch.charCodeAt(0) - 32] ?? 556;
  return w * size / 1000;
}
/** Wrap text into lines no wider than `width`; at most `max` lines, the last one cut with "...". */
export function wrapText(s, width, size, bold = false, max = 3) {
  const words = ascii(s).trim().split(/ +/).filter(Boolean), lines = [];
  let cur = '';
  const fit = w => { let out = ''; for (const ch of w) { if (textWidth(out + ch, size, bold) > width) break; out += ch; } return out || w[0]; };
  for (let word of words) {
    while (textWidth(word, size, bold) > width) {            // a single word wider than the column is broken
      if (cur) { lines.push(cur); cur = ''; }
      const part = fit(word); lines.push(part); word = word.slice(part.length);
    }
    const next = cur ? cur + ' ' + word : word;
    if (textWidth(next, size, bold) <= width) cur = next; else { lines.push(cur); cur = word; }
  }
  if (cur || !lines.length) lines.push(cur);
  if (lines.length > max) {
    const kept = lines.slice(0, max); let last = kept[max - 1];
    while (last && textWidth(last + '...', size, bold) > width) last = last.slice(0, -1);
    kept[max - 1] = last + '...'; return kept;
  }
  return lines;
}

/**
 * doc = { title, subtitle: [lines], summary: [[label, value]], notes: [lines],
 *         sections: [{ heading?, columns: [{ label, w (share of the width), align: 'left'|'right' }], rows: [[cells]],
 *                      totals?: [[label, value]] }], footer: 'short text for every page' }
 */
export function reportPdf(doc) {
  doc = translateDoc(doc);
  const pages = []; let ops = [], y = TOP;
  const full = A4.w - 2 * M;
  const text = (s, x, yy, size, bold = false, color = C.ink) => ops.push(`BT ${color} rg /F${bold ? 2 : 1} ${size} Tf ${x.toFixed(1)} ${yy.toFixed(1)} Td (${esc(s)}) Tj ET`);
  const rText = (s, xRight, yy, size, bold, color) => text(s, xRight - textWidth(s, size, bold), yy, size, bold, color);
  const rect = (x, yy, w, h, color) => ops.push(`${color} rg ${x.toFixed(1)} ${yy.toFixed(1)} ${w.toFixed(1)} ${h.toFixed(1)} re f`);
  const hline = (yy, color = C.line, width = 0.6) => ops.push(`${color} RG ${width} w ${M} ${yy.toFixed(1)} m ${A4.w - M} ${yy.toFixed(1)} l S`);
  const newPage = () => { pages.push(ops); ops = []; y = TOP; };

  // ---- first page: title band
  const subtitle = (doc.subtitle || []).filter(Boolean);
  const bandH = 40 + subtitle.length * 12;
  rect(0, A4.h - bandH, A4.w, bandH, C.band);
  rText('Diwan-e-Hisaab', A4.w - M, A4.h - 24, 8, true, '0.75 0.80 0.88');
  text(wrapText(doc.title, full - 90, 16, true, 1)[0], M, A4.h - 28, 16, true, C.white);
  subtitle.forEach((s, i) => text(wrapText(s, full, 9, false, 1)[0], M, A4.h - 44 - i * 12, 9, false, '0.82 0.86 0.92'));
  y = A4.h - bandH - 16;

  // ---- summary boxes, up to three per row
  const summary = (doc.summary || []).filter(s => s && s[1] !== undefined && s[1] !== null && s[1] !== '');
  for (let i = 0; i < summary.length; i += 3) {
    const row = summary.slice(i, i + 3), gap = 8, bw = (full - gap * (row.length - 1)) / row.length, bh = 42;
    row.forEach(([label, value], j) => {
      const x = M + j * (bw + gap);
      rect(x, y - bh, bw, bh, C.box);
      text(wrapText(label, bw - 16, 7.5, true, 1)[0].toUpperCase(), x + 8, y - 14, 7.5, true, C.muted);
      text(wrapText(value, bw - 16, 13, true, 1)[0], x + 8, y - 32, 13, true, C.ink);
    });
    y -= bh + 8;
  }
  for (const n of (doc.notes || []).filter(Boolean)) {
    for (const l of wrapText(n, full, 8, false, 3)) { text(l, M, y - 9, 8, false, C.muted); y -= 11; }
  }
  y -= 8;

  // ---- tables
  for (const sec of doc.sections || []) {
    const cols = sec.columns, total = cols.reduce((a, c) => a + c.w, 0);
    const xs = []; let x = M; for (const c of cols) { xs.push(x); x += full * c.w / total; }
    const widths = cols.map(c => full * c.w / total), PAD = 4, SIZE = 8.5, LH = 10.5;
    // a left-aligned column after a right-aligned one starts a little further in, so the two never touch
    const lpad = cols.map((c, i) => i && cols[i - 1].align === 'right' && c.align !== 'right' ? 12 : PAD);
    const head = () => {
      const lines = cols.map((c, i) => wrapText(c.label, widths[i] - PAD - lpad[i], 7.5, true, 2));
      const h = Math.max(...lines.map(l => l.length)) * 9 + 8;
      rect(M, y - h, full, h, C.head);
      lines.forEach((ls, i) => ls.forEach((l, k) => cols[i].align === 'right'
        ? rText(l.toUpperCase(), xs[i] + widths[i] - PAD, y - 11 - k * 9, 7.5, true, C.muted)
        : text(l.toUpperCase(), xs[i] + lpad[i], y - 11 - k * 9, 7.5, true, C.muted)));
      y -= h;
    };
    const room = h => { if (y - h < BOTTOM) { newPage(); text(`${ascii(doc.title)} (${T('continued')})`, M, y - 10, 9, true, C.muted); y -= 20; head(); } };
    if (sec.heading) { room(60); text(sec.heading, M, y - 12, 11, true); y -= 20; }
    room(40); head();
    if (!sec.rows.length) { text(T('Nothing to show.'), M + PAD, y - 13, SIZE, false, C.muted); y -= 20; }
    sec.rows.forEach((row, r) => {
      const cells = cols.map((c, i) => wrapText(row[i] ?? '', widths[i] - PAD - lpad[i], SIZE, false, c.align === 'right' ? 1 : 3));
      const h = Math.max(...cells.map(l => l.length)) * LH + 7;
      room(h);
      if (r % 2) rect(M, y - h, full, h, C.zebra);
      cells.forEach((ls, i) => ls.forEach((l, k) => cols[i].align === 'right'
        ? rText(l, xs[i] + widths[i] - PAD, y - 11 - k * LH, SIZE)
        : text(l, xs[i] + lpad[i], y - 11 - k * LH, SIZE)));
      y -= h;
    });
    hline(y);
    for (const [label, value] of sec.totals || []) {
      room(18);
      const lw = wrapText(label, full * 0.6, 9, true, 1)[0];
      rText(lw, A4.w - M - 120, y - 13, 9, true, C.muted);
      rText(String(value), A4.w - M - PAD, y - 13, 10, true);
      y -= 17;
    }
    y -= 14;
  }
  pages.push(ops);

  // ---- footer on every page, then the file
  const n = pages.length;
  pages.forEach((p, i) => {
    p.push(`${C.line} RG 0.6 w ${M} 34 m ${A4.w - M} 34 l S`);
    const left = ascii(doc.footer || doc.title).slice(0, 90);
    p.push(`BT ${C.muted} rg /F1 7.5 Tf ${M} 22 Td (${esc(left)}) Tj ET`);
    const right = T(`Page ${i + 1} of ${n}`);
    p.push(`BT ${C.muted} rg /F1 7.5 Tf ${(A4.w - M - textWidth(right, 7.5)).toFixed(1)} 22 Td (${esc(right)}) Tj ET`);
  });
  const objs = ['<< /Type /Catalog /Pages 2 0 R >>', `<< /Type /Pages /Kids [${pages.map((_, i) => `${5 + 2 * i} 0 R`).join(' ')}] /Count ${n} >>`,
    '<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>',
    '<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>'];
  pages.forEach((p, i) => {
    const stream = p.join('\n');
    objs.push(`<< /Type /Page /Parent 2 0 R /MediaBox [0 0 ${A4.w} ${A4.h}] /Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> /Contents ${6 + 2 * i} 0 R >>`,
      `<< /Length ${stream.length} >>\nstream\n${stream}\nendstream`);
  });
  let pdf = '%PDF-1.4\n'; const offsets = [];
  objs.forEach((o, i) => { offsets.push(pdf.length); pdf += `${i + 1} 0 obj\n${o}\nendobj\n`; });
  const start = pdf.length;
  pdf += `xref\n0 ${objs.length + 1}\n0000000000 65535 f \n` + offsets.map(o => String(o).padStart(10, '0') + ' 00000 n \n').join('') + `trailer\n<< /Size ${objs.length + 1} /Root 1 0 R >>\nstartxref\n${start}\n%%EOF`;
  const out = new Uint8Array(pdf.length); for (let i = 0; i < pdf.length; i++) out[i] = pdf.charCodeAt(i) & 255; return out;
}

function translateDoc(doc) {
  const tt = s => typeof s === 'string' ? T(s) : s;
  return { ...doc, title: tt(doc.title), subtitle: (doc.subtitle || []).map(tt), notes: (doc.notes || []).map(tt), footer: tt(doc.footer),
    summary: (doc.summary || []).map(([l, v]) => [tt(l), v]),
    sections: (doc.sections || []).map(s => ({ ...s, heading: tt(s.heading), columns: s.columns.map(c => ({ ...c, label: tt(c.label) })),
      rows: s.rows.map(r => r.map((cell, i) => s.columns[i]?.tr ? tt(cell) : cell)), totals: (s.totals || []).map(([l, v]) => [tt(l), v]) })) };
}

export const rupees = n => { const v = Math.round(Number(n) || 0); return (v < 0 ? '-Rs ' : 'Rs ') + Math.abs(v).toLocaleString('en-US'); };
