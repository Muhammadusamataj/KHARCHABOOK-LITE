// Offline exports from the phone's last-synced copy (Android 1.0.18). Read-only: never changes PC or local records.
// Pure functions (no Capacitor) so test/export_parity.mjs can check them on Windows; main.js only writes the bytes.
import { zipSync, strToU8 } from 'fflate';
import { signed } from './store.js';

const dmy = d => { const [y, m, dd] = String(d || '').split('-'); return y ? `${dd}/${m}/${y}` : ''; };
const pad = n => String(n).padStart(2, '0');
export const PDF_LINES_PER_PAGE = 60;

/** Conflict and Not-on-computer entries are left out of every total, as on the register screen (AGENTS.md rule 3). */
export const needsReview = r => !r.confirmed && (r.status === 'conflict' || r.status === 'missing');
/** The register screen's own wording for an entry's state. */
export function exportStatus(r) {
  if (r.confirmed) return 'Confirmed on the computer';
  if (r.status === 'conflict') return 'Conflict (not in totals)';
  if (r.status === 'missing') return 'Not on computer (not in totals)';
  return 'Phone only: ' + (r.status === 'pending' ? (r.sent ? 'Waiting for Windows confirmation' : 'Saved locally') : r.status === 'failed' ? 'Failed' : 'Synced');
}
export function exportTotals(rows) {
  const counted = rows.filter(r => !needsReview(r)), review = rows.filter(needsReview), sum = list => list.reduce((a, r) => a + signed(r), 0);
  return { entries: rows.length, net: sum(counted), review: review.length, review_net: sum(review) };
}
function footer(rows) {
  const t = exportTotals(rows);
  return [['Entries', t.entries], ['Net', t.net], ...(t.review ? [[`Need review, not in Net (${t.review} conflict / not on computer)`, t.review_net]] : [])];
}
function header(name, { generated, filter } = {}) {
  return [`${name} - offline statement from the phone`, `Generated ${generated} from the last synced copy. The computer's books are unchanged.`,
    filter ? `Filtered list: ${filter}. Only the matching entries are included.` : 'All entries in this register.'];
}
/** Local date-time stamp for file names, so a file left by an earlier install never blocks a new save. */
export const exportStamp = (d = new Date()) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}_${pad(d.getHours())}${pad(d.getMinutes())}${pad(d.getSeconds())}`;
export function offlineExportName(name, ext, stamp = exportStamp()) {
  const base = String(name || 'Register').replace(/[\\\/:*?"<>|\x00-\x1f]/g, '_').slice(0, 60) || 'Register';
  return `KharchaBook/${base}_${stamp}.${ext}`;
}

const COLUMNS = ['Date', 'Voucher', 'Description', 'Category', 'Qty', 'Unit', 'Amount', 'Direction', 'Status'];
const NUMERIC = [4, 6];   // only Qty and Amount may become number cells; Voucher "0012" stays text
export function offlineXlsx(rows, name, opts = {}) {
  const x = s => String(s ?? '').replace(/[\x00-\x08\x0b\x0c\x0e-\x1f]/g, '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
  const col = n => { let s = ''; while (n >= 0) { s = String.fromCharCode(65 + (n % 26)) + s; n = Math.floor(n / 26) - 1; } return s; };
  const num = v => v !== '' && v !== null && Number.isFinite(Number(v)) && /^-?\d+(\.\d+)?$/.test(String(v));
  // every row: [cells, column indexes that may be number cells]
  const data = [...header(name, opts).map(l => [[l], []]), [[], []], [COLUMNS, []],
    ...rows.map(r => [[dmy(r.date), String(r.voucher ?? ''), r.description || '', (r.category || '') + (r.subcategory ? ' > ' + r.subcategory : ''), r.qty ?? '', r.unit || '', r.direction === 'adjustment' ? -r.amount : r.amount, r.direction || 'expense', exportStatus(r)], NUMERIC]),
    [[], []], ...footer(rows).map(([label, value]) => [[label, value], [1]])];
  const cell = (v, ref, numeric) => numeric && num(v) ? `<c r="${ref}"><v>${Number(v)}</v></c>` : `<c r="${ref}" t="inlineStr"><is><t xml:space="preserve">${x(v)}</t></is></c>`;
  const sheet = `<?xml version="1.0" encoding="UTF-8" standalone="yes"?><worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>${data.map(([row, numeric], i) => `<row r="${i + 1}">${row.map((v, j) => cell(v, col(j) + (i + 1), numeric.includes(j))).join('')}</row>`).join('')}</sheetData></worksheet>`;
  const types = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/></Types>';
  const rels = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>';
  const wb = `<?xml version="1.0" encoding="UTF-8" standalone="yes"?><workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="Register" sheetId="1" r:id="rId1"/></sheets></workbook>`;
  const wbr = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/></Relationships>';
  return zipSync({ '[Content_Types].xml': strToU8(types), '_rels/.rels': strToU8(rels), 'xl/workbook.xml': strToU8(wb), 'xl/_rels/workbook.xml.rels': strToU8(wbr), 'xl/worksheets/sheet1.xml': strToU8(sheet) }, { level: 6 });
}

/** A plain PDF (standard Helvetica, no embedded font), PDF_LINES_PER_PAGE lines per page, footer on the last page. */
/** 2.9.x: a plain PDF from ready lines of text (supplier hisaab, a My Page), the same simple format as the register PDF. */
export function linesPdf(name, lines) {
  const e = s => String(s ?? '').replace(/\\/g, '\\\\').replace(/\(/g, '\\(').replace(/\)/g, '\\)').replace(/[^\x20-\x7e]/g, '?');
  const wrap = s => { const out = []; let rest = String(s); while (rest.length > 100) { out.push(rest.slice(0, 100)); rest = '    ' + rest.slice(100); } out.push(rest); return out; };
  const all = lines.flatMap(wrap);
  const pages = []; for (let i = 0; i < all.length; i += PDF_LINES_PER_PAGE) pages.push(all.slice(i, i + PDF_LINES_PER_PAGE));
  if (!pages.length) pages.push(['']);
  const objs = ['<< /Type /Catalog /Pages 2 0 R >>', `<< /Type /Pages /Kids [${pages.map((_, i) => `${4 + 2 * i} 0 R`).join(' ')}] /Count ${pages.length} >>`,
    '<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>'];
  pages.forEach((page, i) => {
    const stream = `BT /F1 10 Tf 40 800 Td 12 TL ${page.map(l => `(${e(l)}) Tj T*`).join('\n')} ET\nBT /F1 8 Tf 40 30 Td (${e(`${name} - page ${i + 1} of ${pages.length}`)}) Tj ET`;
    objs.push(`<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 3 0 R >> >> /Contents ${5 + 2 * i} 0 R >>`, `<< /Length ${stream.length} >>\nstream\n${stream}\nendstream`);
  });
  let pdf = '%PDF-1.4\n'; const offsets = [];
  objs.forEach((o, i) => { offsets.push(pdf.length); pdf += `${i + 1} 0 obj\n${o}\nendobj\n`; });
  const start = pdf.length;
  pdf += `xref\n0 ${objs.length + 1}\n0000000000 65535 f \n` + offsets.map(o => String(o).padStart(10, '0') + ' 00000 n \n').join('') + `trailer\n<< /Size ${objs.length + 1} /Root 1 0 R >>\nstartxref\n${start}\n%%EOF\n`;
  const out = new Uint8Array(pdf.length); for (let i = 0; i < pdf.length; i++) out[i] = pdf.charCodeAt(i) & 255; return out;
}

export function offlinePdf(rows, name, opts = {}) {
  const e = s => String(s ?? '').replace(/\\/g, '\\\\').replace(/\(/g, '\\(').replace(/\)/g, '\\)').replace(/[^\x20-\x7e]/g, '?');
  const wrap = (s, width = 100) => { const out = []; let rest = String(s); while (rest.length > width) { out.push(rest.slice(0, width)); rest = '    ' + rest.slice(width); } out.push(rest); return out; };
  const lines = [...header(name, opts), 'Urdu text shows as ? in this PDF (standard font). Use the Excel file to read it.', '',
    'Date | Voucher | Description | Amount | Status',
    ...rows.flatMap(r => wrap(`${dmy(r.date)} | ${r.voucher || '-'} | ${r.description || ''} | ${r.direction === 'adjustment' ? '-' : ''}${r.amount} | ${exportStatus(r)}`)), '',
    ...footer(rows).map(([label, value]) => `${label}: ${value}`)];
  const pages = []; for (let i = 0; i < lines.length; i += PDF_LINES_PER_PAGE) pages.push(lines.slice(i, i + PDF_LINES_PER_PAGE));
  // objects: 1 catalog, 2 pages, 3 font, then a Page and its Contents for every page
  const objs = ['<< /Type /Catalog /Pages 2 0 R >>', `<< /Type /Pages /Kids [${pages.map((_, i) => `${4 + 2 * i} 0 R`).join(' ')}] /Count ${pages.length} >>`,
    '<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>'];
  pages.forEach((page, i) => {
    const stream = `BT /F1 10 Tf 40 800 Td 12 TL ${page.map(l => `(${e(l)}) Tj T*`).join('\n')} ET\nBT /F1 8 Tf 40 30 Td (${e(`${name} - page ${i + 1} of ${pages.length}`)}) Tj ET`;
    objs.push(`<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 3 0 R >> >> /Contents ${5 + 2 * i} 0 R >>`, `<< /Length ${stream.length} >>\nstream\n${stream}\nendstream`);
  });
  let pdf = '%PDF-1.4\n'; const offsets = [];
  objs.forEach((o, i) => { offsets.push(pdf.length); pdf += `${i + 1} 0 obj\n${o}\nendobj\n`; });
  const start = pdf.length;
  pdf += `xref\n0 ${objs.length + 1}\n0000000000 65535 f \n` + offsets.map(o => String(o).padStart(10, '0') + ' 00000 n \n').join('') + `trailer\n<< /Size ${objs.length + 1} /Root 1 0 R >>\nstartxref\n${start}\n%%EOF`;
  const out = new Uint8Array(pdf.length); for (let i = 0; i < pdf.length; i++) out[i] = pdf.charCodeAt(i) & 255; return out;
}

/** Names for the receipts ZIP: never two the same (case-insensitive), never empty or made only of dots. */
export function receiptZipNames(names) {
  const used = new Set();
  return names.map((raw, i) => {
    let base = String(raw ?? '').replace(/[\\\/:*?"<>|\x00-\x1f]/g, '_').trim();
    if (!base || /^\.+$/.test(base)) base = `receipt-${i + 1}`;
    let name = base;
    for (let n = i + 1; used.has(name.toLowerCase()); n++) name = `${n}-${base}`;
    used.add(name.toLowerCase());
    return name;
  });
}
