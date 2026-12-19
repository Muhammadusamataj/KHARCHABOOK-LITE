// Offline exports from the phone's last-synced copy (Android 1.0.18). Read-only: never changes PC or local records.
// Pure functions (no Capacitor) so test/export_parity.mjs can check them on Windows; main.js only writes the bytes.
import { zipSync, strToU8 } from 'fflate';
import { signed } from './store.js';
import { reportPdf, rupees } from './report_pdf.js';

const dmy = d => { const [y, m, dd] = String(d || '').split('-'); return y ? `${dd}/${m}/${y}` : ''; };
const pad = n => String(n).padStart(2, '0');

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
  return `Diwan-e-Hisaab/${base}_${stamp}.${ext}`;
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

/** The register as a clean table PDF (report_pdf.js): the same rows, Net and need-review lines as the Excel file. */
export function offlinePdf(rows, name, opts = {}) {
  const t = exportTotals(rows);
  const amount = r => rupees(r.direction === 'adjustment' ? -r.amount : r.amount);
  const status = r => r.confirmed ? 'Confirmed' : r.status === 'conflict' ? 'Conflict - not in Net' : r.status === 'missing' ? 'Not on computer - not in Net'
    : r.status === 'pending' ? (r.sent ? 'Waiting for computer' : 'Saved on phone') : r.status === 'failed' ? 'Failed' : 'Synced';
  return reportPdf({
    title: name || 'Register',
    subtitle: [`Statement from the phone - ${opts.generated ? dmy(opts.generated) : ''}`],
    summary: [['Entries', String(t.entries)], ['Net', rupees(t.net)], ...(t.review ? [[`Need review (${t.review})`, rupees(t.review_net)]] : [])],
    notes: [opts.filter ? `Filtered list: ${opts.filter}. Only the matching entries are included.` : 'All entries in this register.',
      'From the last synced copy; the computer\'s books are unchanged. Urdu text shows as ? in this PDF: use the Excel file to read it.'],
    sections: [{
      columns: [{ label: 'Date', w: 13 }, { label: 'Voucher', w: 10 }, { label: 'Description', w: 41 }, { label: 'Amount', w: 15, align: 'right' }, { label: 'Status', w: 21, tr: true }],
      rows: rows.map(r => [dmy(r.date), r.voucher || '-', [r.description, r.category && `(${r.category}${r.subcategory ? ' > ' + r.subcategory : ''})`].filter(Boolean).join(' '), amount(r), status(r)]),
      totals: [['Entries', String(t.entries)], ['Net', rupees(t.net)], ...(t.review ? [[`Need review, not in Net (${t.review} conflict / not on computer)`, rupees(t.review_net)]] : [])],
    }],
    footer: `${name || 'Register'} - Diwan-e-Hisaab`,
  });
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
