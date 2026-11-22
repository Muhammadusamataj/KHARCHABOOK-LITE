"""Read-only bill appendix. Every attachment reference is retained, including failures.
PDF pages keep vector text; only page geometry is normalized for A4 printing.
"""
import io
import warnings
import time
from collections import Counter
from PIL import Image, ImageOps
from pypdf import PdfReader, PdfWriter, Transformation
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import ImageReader
from reportlab.platypus import SimpleDocTemplate, Paragraph, Table, TableStyle, Spacer
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.colors import HexColor
import attachments
from project_file import voucher_order
import report_pdf
from report_pdf import esc, money, _fonts
F = report_pdf.F

W, H = A4
M = 32
# Fail the whole export explicitly rather than return a silently truncated book.
MAX_REFERENCES = 1000
MAX_SOURCE_BYTES = 256*1024*1024
MAX_PAGES = 3000
MAX_SECONDS = 120

class BookLimitError(ValueError):
    pass


def overlay(label, footer, warning=None, number=None):
    b = io.BytesIO()
    c = canvas.Canvas(b, pagesize=A4)
    c.setFont(F['r'], 8)
    c.setFillColor(HexColor('#0b7a75'))
    c.drawString(M, H-22, label)
    c.setFillColor(HexColor('#64646b'))
    c.drawString(M, 18, footer)
    if number is not None:
        c.drawRightString(W-M, 18, f'PDF page {number}')
    if warning:
        p = Paragraph(esc(warning), ParagraphStyle('warning', fontName=F['r'], fontSize=12, leading=18))
        _, h = p.wrap(W-2*M, H-100)
        p.drawOn(c, M, H-80-h)
    c.showPage(); c.save()
    return PdfReader(b).pages[0]


def receipt_pages(a):
    path = attachments.file_path(a['sha256'], attachments.TYPES[a['mime']])
    if not path.is_file():
        raise ValueError('Missing receipt file')
    if path.stat().st_size != a['size'] or attachments.sha256_file(path) != a['sha256']:
        raise ValueError('Damaged receipt file (integrity check failed)')
    if a['mime'] == 'application/pdf':
        reader = PdfReader(path, strict=True)
        if reader.is_encrypted:
            raise ValueError('Encrypted PDF cannot be printed; attach an unlocked copy')
        if not reader.pages:
            raise ValueError('PDF has no pages')
        if len(reader.pages) > MAX_PAGES:
            raise BookLimitError('A receipt exceeds the 3000-page export limit. Choose a smaller file or date range.')
        source = PdfWriter(clone_from=reader)
        pages = []
        for src in source.pages:
            # Visible annotations/form fields need flattening before geometry changes.
            # Do not quietly discard handwritten notes or interactive invoice values.
            if any(a.get_object().get('/Subtype') != '/Link' for a in src.get('/Annots', [])):
                raise ValueError('PDF has annotations or form fields; print it to PDF and attach that flattened copy')
            src.transfer_rotation_to_content()
            # Full original media box, rather than a possibly cropped viewer box.
            src.cropbox = src.mediabox
            x, y = float(src.mediabox.left), float(src.mediabox.bottom)
            w, h = float(src.mediabox.width), float(src.mediabox.height)
            if w <= 0 or h <= 0:
                raise ValueError('Invalid PDF page size')
            scale = min((W-2*M)/w, (H-80)/h)
            target = PdfWriter()
            page = target.add_blank_page(width=W, height=H)
            page.merge_transformed_page(src, Transformation().translate(-x, -y).scale(scale).translate(
                (W-w*scale)/2, 40+(H-80-h*scale)/2))
            # Supporting appendix is print content, not an interactive document.
            if '/Annots' in page:
                del page['/Annots']
            pages.append(page)
        return pages
    with warnings.catch_warnings():
        warnings.simplefilter('error', Image.DecompressionBombWarning)
        with Image.open(path) as original:
            im = ImageOps.exif_transpose(original)
            im.load()
            if im.width*im.height > attachments.MAX_PIXELS:
                raise ValueError('Image exceeds safe pixel limit')
            rgba = im.convert('RGBA')
            white = Image.new('RGB', im.size, 'white')
            white.paste(rgba, mask=rgba.getchannel('A'))
            # EXIF determines orientation; never turn correctly oriented invoice text sideways.
            width_scale = (W-2*M)/white.width
            # Very long thermal receipts need overlapping continuations, rather than
            # shrinking the entire invoice until its text is too small to read.
            long_image = white.height*width_scale > (H-80)*1.6
            scale = width_scale if long_image else min(width_scale, (H-80)/white.height)
            strip_height = max(1, int((H-80)/scale)) if long_image else white.height
            overlap = min(strip_height//10, max(1, int(40/scale))) if long_image else 0
            pages = []
            top = 0
            while top < white.height:
                bottom = min(white.height, top+strip_height)
                strip = white.crop((0, top, white.width, bottom))
                w, h = strip.width*scale, strip.height*scale
                b = io.BytesIO(); c = canvas.Canvas(b, pagesize=A4)
                c.drawImage(ImageReader(strip), (W-w)/2, H-40-h, w, h)
                c.showPage(); c.save()
                pages.append(PdfReader(b).pages[0])
                if bottom == white.height: break
                top = bottom-overlap
            return pages


def index_pdf(ledger, records, counts, offset, scope, section='bills'):
    style = ParagraphStyle('index', fontName=F['r'], fontSize=8, leading=11, wordWrap='CJK')
    p = lambda text: Paragraph(esc(text), style)
    b = io.BytesIO()
    doc = SimpleDocTemplate(b, pagesize=A4, leftMargin=M, rightMargin=M, topMargin=40, bottomMargin=40)
    story = [Paragraph(('Supporting documents index · ' if section=='supporting' else 'Bill index · ')+esc(ledger['name']), ParagraphStyle('title', fontName=F['s'], fontSize=19, leading=24)),
             Spacer(1, 12), p(scope), Spacer(1, 8),
             p(f"{counts['included']} included references · {counts['failed']} missing/unreadable references · "
               +(f"{counts['duplicates']} repeated content references (all retained)." if section=='supporting' else f"{counts['without']} entries without receipts · {counts['duplicates']} repeated content references (all retained).")
               +(f" {counts['shared']} shared bill references (one original file each)." if counts.get('shared') else '')),
             Spacer(1, 8), p('WARNING: Missing or unreadable files have a warning page. Check every failed reference before handover.' if counts['failed'] else 'All referenced files were included.'),
             Spacer(1, 8), p(('No supporting documents selected or recorded.' if section=='supporting' else 'No receipts are attached in this selection.') if not counts['included'] and not counts['failed'] else 'Original file references are listed below.'),
             Spacer(1, 8), p('Independent project records. Added dates show when the files were stored. Financial amounts apply to the expense ledger. Every selected reference is retained, including files also printed with bills. Very long images continue across overlapping pages.' if section=='supporting' else 'Amounts identify ledger entries, not attachment totals. An entry amount repeats for each of its attachments. Bills are grouped by voucher in natural numeric order; entries without a voucher follow by date. No references are deduplicated. Very long images continue across overlapping pages.'), Spacer(1, 12)]
    data = [[p(s) for s in (['Paper ref.', 'Added / description', 'Financial amount', 'Original filename / status', 'Pages'] if section=='supporting' else ['Voucher', 'Date / description', 'Amount (PKR)', 'Original filename / status', 'Pages'])]]
    for r in records:
        x, a = r['entry'], r['attachment']
        start = offset+r['start']+1
        end = start+r['count']-1
        refs = (str(start) if start == end else f'{start}–{end}') if r['count'] else '—'
        signed = None if x.get('is_supporting') else (x['amount'] if x['direction']=='expense' else -x['amount'])
        data.append([p((x.get('paper_ref') or '—') if x.get('is_supporting') else (x.get('voucher') or 'No voucher')),
                     p(x['date']+' / '+x['description']), p('—' if signed is None else money(signed)),
                     p((a['name'] if a else 'No attachment')+' / '+r['status']), p(refs)])
    table = Table(data, colWidths=[65, 155, 70, W-2*M-345, 55], repeatRows=1, splitInRow=1)
    table.setStyle(TableStyle([('VALIGN',(0,0),(-1,-1),'TOP'), ('BACKGROUND',(0,0),(-1,0),HexColor('#e8f5f3')),
                              ('LINEBELOW',(0,0),(-1,-1),.3,HexColor('#dedee3')), ('TOPPADDING',(0,0),(-1,-1),7), ('BOTTOMPADDING',(0,0),(-1,-1),7)]))
    story.append(table)
    def footer(c, d):
        c.setFont(F['r'], 8); c.drawString(M, 20, f'{"Supporting index" if section=="supporting" else "Bill index"} · PDF page {d.page + counts["prefix"]}')
    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    return b.getvalue()


def build(ledger, entries, linked, prefix=(), scope='Full register', fontdir='static/fonts', section='bills'):
    global F
    _fonts(fontdir)
    F = report_pdf.F
    started = time.monotonic()
    refs = [a for aa in linked.values() for a in aa]
    if len(refs) > MAX_REFERENCES or sum(a['size'] for a in refs) > MAX_SOURCE_BYTES:
        raise BookLimitError('Bill book exceeds 1000 references or 256 MB of source files. Choose a smaller date range or selection.')
    entries = sorted(entries, key=lambda x: (*voucher_order(x),x.get('created_at','')))
    # Stable sort retains the ledger's rowid tie-break for same-date/time entries.
    appendix = PdfWriter(); records = []
    repeated_pages = {}; cached_bytes = 0
    # A shared bill is one attachment id linked to several items. Count the original
    # once for repeated-content purposes, but point every item at its appendix pages.
    unique_refs = {a['id']: a for a in refs}
    shared_refs = len(refs)-len(unique_refs)
    hashes = Counter(a['sha256'] for a in unique_refs.values())
    counts = dict(included=0, failed=0, without=0, duplicates=sum(n-1 for n in hashes.values()), prefix=0, shared=shared_refs)
    rendered = {}
    for x in entries:
        aa = linked.get(x['id'], [])
        if not aa:
            counts['without'] += 1
            records.append(dict(entry=x, attachment=None, start=0, count=0, status='No receipt attached'))
        for a in aa:
            if a['id'] in rendered:
                start, count = rendered[a['id']]
                records.append(dict(entry=x, attachment=a, start=start, count=count, status='Shared bill · one original file'))
                continue
            if time.monotonic()-started > MAX_SECONDS:
                raise BookLimitError('Bill book exceeded the 120-second processing budget. Choose a smaller date range.')
            start = len(appendix.pages)
            try:
                if x.get('is_supporting') and a['mime'].startswith('application/vnd.openxmlformats-'):
                    raise ValueError('Office document available as an original download from Supporting Documents')
                cache_key = (a['sha256'], a['mime'], a['size'])
                normalized = repeated_pages.get(cache_key)
                if normalized is None:
                    pages = receipt_pages(a)
                    # Validate every page before the appendix references it. Reuse only the
                    # validated bytes of identical originals, with a bounded per-report cache.
                    check = PdfWriter()
                    for page in pages: check.add_page(page)
                    temp = io.BytesIO(); check.write(temp)
                    normalized = temp.getvalue()
                    if hashes[a['sha256']]>1 and cached_bytes+len(normalized)<=16*1024*1024:
                        repeated_pages[cache_key] = normalized
                        cached_bytes += len(normalized)
                pages = list(PdfReader(io.BytesIO(normalized)).pages)
                status = 'Included'+(' · repeated content retained' if hashes[a['sha256']]>1 else '')
                counts['included'] += 1
            except BookLimitError:
                raise
            except Exception as e:
                status = str(e) if isinstance(e, ValueError) else 'Unreadable receipt (damaged or unsupported content)'
                if x.get('is_supporting'):status=status.replace('receipt','document')
                pages = [overlay('', '', f"{'DOCUMENT WARNING' if x.get('is_supporting') else 'RECEIPT WARNING'}: {a['name']}: {status}. Original attachment unchanged.")]
                counts['failed'] += 1
            if start+len(pages) > MAX_PAGES:
                raise BookLimitError('Bill book exceeds 3000 receipt pages. Choose a smaller date range.')
            for i, page in enumerate(pages):
                label = (f"Supporting document · added {x['date']} · page {i+1}/{len(pages)}" if x.get('is_supporting') else f"Voucher {x.get('voucher') or 'not assigned'} · {x['date']} · receipt {i+1}/{len(pages)}")
                page = appendix.add_page(page)
                index_name = 'supporting documents index' if x.get('is_supporting') else 'bill index'
                page.merge_page(overlay(label, f'Original attachment · see {index_name}'))
            rendered[a['id']] = (start, len(pages))
            records.append(dict(entry=x, attachment=a, start=start, count=len(pages), status=status))
    writer = PdfWriter()
    for data in prefix:
        writer.append(PdfReader(io.BytesIO(data)))
    counts['prefix'] = len(writer.pages)
    # Resolve index pagination before assigning absolute appendix page references.
    nindex = 0
    for _ in range(20):
        index = index_pdf(ledger, records, counts, counts['prefix']+nindex, scope, section)
        n = len(PdfReader(io.BytesIO(index)).pages)
        if n == nindex: break
        nindex = n
    else:
        raise ValueError('Bill index pagination did not stabilize')
    writer.append(PdfReader(io.BytesIO(index)))
    for i, page in enumerate(appendix.pages):
        page.merge_page(overlay('', '', number=len(writer.pages)+1))
        writer.add_page(page)
    title = 'Final project handover' if section=='supporting' else 'Project report and bills' if prefix else 'Bill book'
    writer.add_metadata({'/Title': ledger['name']+' — '+title, '/Author':'KharchaBook Lite'})
    out = io.BytesIO(); writer.write(out)
    return out.getvalue()
