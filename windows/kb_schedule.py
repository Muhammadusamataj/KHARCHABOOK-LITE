"""Plot construction milestones and diary; never posts financial entries."""
import datetime
import re
import uuid

import store
import project_file

PREFIX = 'plot_schedule:'
STATUSES = ('Planned', 'In Progress', 'Completed', 'Delayed')

def _plot(c, lid):
    ledger = store.get_ledger(c, lid)
    if not ledger or ledger['type'] != 'plot':
        raise store.Invalid('Choose a Plot register.')
    return ledger

def _date(value, partial=False):
    value = str(value or '').strip()
    if not value:
        return ''
    try:
        if partial and re.fullmatch(r'\d{4}-\d{2}', value):
            datetime.date.fromisoformat(value + '-01')
        elif partial and re.fullmatch(r'--\d{2}-\d{2}', value):
            datetime.date.fromisoformat('2000' + value[1:])
        elif datetime.date.fromisoformat(value).isoformat() != value:
            raise ValueError()
    except ValueError:
        raise store.Invalid('Use YYYY-MM-DD, YYYY-MM for a month, or --MM-DD if the year is unknown.')
    return value

def _text(value, maximum, required=False):
    value = str(value or '').strip()
    if len(value) > maximum or (required and not value):
        raise store.Invalid('Enter the required text within the allowed length.')
    return value

def get(c, lid):
    _plot(c, lid)
    return store.get_meta(c, PREFIX + lid, {'milestones': []})

def save_milestone(c, lid, data, source='desktop'):
    state = get(c, lid)
    items = state['milestones']
    mid = str(data.get('id') or '')
    old = next((m for m in items if m['id'] == mid), None) if mid else None
    if mid and not old:
        raise store.Invalid('Milestone not found.')
    if old and data.get('revision') != old['revision']:
        raise store.Invalid('This milestone changed elsewhere. Reopen it before saving.')
    if not old and len(items) >= 200:
        raise store.Invalid('This project has reached the milestone limit.')
    status = data.get('status', 'Planned')
    if status not in STATUSES:
        raise store.Invalid('Choose a milestone status.')
    start, finish = _date(data.get('actual_start')), _date(data.get('actual_finish'))
    if start and finish and finish < start:
        raise store.Invalid('Actual finish cannot be before actual start.')
    order = data.get('order', 0)
    if type(order) is not int or not -100000 <= order <= 100000:
        raise store.Invalid('Enter a valid milestone order.')
    item = {'id': mid or uuid.uuid4().hex, 'title': _text(data.get('title'), 150, True),
            'target': _date(data.get('target'), True), 'actual_start': start, 'actual_finish': finish,
            'status': status, 'notes': _text(data.get('notes'), 4000), 'order': order,
            'created_at': old['created_at'] if old else store.now(), 'updated_at': store.now(),
            'revision': old['revision'] + 1 if old else 1, 'progress': old['progress'] if old else []}
    if old:
        items[items.index(old)] = item
    else:
        items.append(item)
    store.set_meta(c, PREFIX + lid, state)
    store.hist(c, 'update' if old else 'create', 'construction_milestone', item['id'], lid,
               'Construction milestone saved: ' + item['title'], before=old, after=item, source=source)
    return item

def save_progress(c, lid, mid, data, source='desktop'):
    state = get(c, lid)
    milestone = next((m for m in state['milestones'] if m['id'] == mid), None)
    if not milestone:
        raise store.Invalid('Milestone not found.')
    entries = milestone['progress']
    pid = str(data.get('id') or '')
    old = next((e for e in entries if e['id'] == pid), None) if pid else None
    if pid and not old:
        raise store.Invalid('Progress entry not found.')
    if old and data.get('revision') != old['revision']:
        raise store.Invalid('This entry changed elsewhere. Reopen it before saving.')
    if not old and len(entries) >= 5000:
        raise store.Invalid('This milestone has reached the progress entry limit.')
    percent = data.get('percent')
    if type(percent) is not int or not 0 <= percent <= 100:
        raise store.Invalid('Progress must be a whole number from 0 to 100.')
    day = _date(data.get('date'))
    if not day:
        raise store.Invalid('Choose the date of work.')
    work_time = str(data.get('time', old.get('time','') if old else '') or '').strip()
    if work_time:
        try:
            if not re.fullmatch(r'\d{2}:\d{2}', work_time): raise ValueError()
            datetime.time.fromisoformat(work_time)
        except ValueError: raise store.Invalid('Choose a valid work time.')
    ids = data.get('documents', [])
    if not isinstance(ids, list) or len(ids) > 100 or len(ids) != len(set(ids)):
        raise store.Invalid('Choose up to 100 distinct photos.')
    for did in ids:
        doc = project_file.get(c, str(did), include_deleted=True)
        if (not doc or doc['ledger_id'] != lid or not project_file.attachment(c, doc)['mime'].startswith('image/')
            or (doc.get('deleted_at') and (not old or did not in old.get('documents', [])))):
            raise store.Invalid('Choose photos belonging to this project.')
    item = {'id': pid or uuid.uuid4().hex, 'date': day, 'time': work_time, 'percent': percent,
            'description': _text(data.get('description'), 1000, True), 'notes': _text(data.get('notes'), 4000),
            'documents': ids, 'created_at': old['created_at'] if old else store.now(),
            'updated_at': store.now(), 'revision': old['revision'] + 1 if old else 1}
    if old:
        entries[entries.index(old)] = item
    else:
        entries.append(item)
    store.set_meta(c, PREFIX + lid, state)
    store.hist(c, 'update' if old else 'create', 'construction_progress', item['id'], lid,
               'Construction progress saved: ' + milestone['title'], before=old, after=item, source=source)
    return item


def timeline_pdf(ledger, state, fontdir):
    """Printable chronology only; photo originals remain in the selected Project File section."""
    import io
    import report_pdf
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    report_pdf._fonts(fontdir)
    fonts = report_pdf.F
    heading = ParagraphStyle('construction_heading', fontName=fonts['s'], fontSize=17, leading=22)
    body = ParagraphStyle('construction_body', fontName=fonts['r'], fontSize=9, leading=13, spaceAfter=5)
    sub = ParagraphStyle('construction_sub', fontName=fonts['s'], fontSize=11, leading=15, spaceBefore=8, spaceAfter=4)
    paragraph = lambda text, style=body: Paragraph(report_pdf.esc(str(text)), style)
    def date_label(value):
        if not value:return 'Not set'
        if value.startswith('--'):return value[5:7]+'/'+value[2:4]+' (year unconfirmed)'
        if len(value)==7:return value[5:7]+'/'+value[:4]+' (month)'
        return '/'.join(reversed(value.split('-')))
    story=[paragraph('Construction timeline — '+ledger['name'],heading), Spacer(1,8),
           paragraph('Planned and recorded site progress; not a financial ledger. Selected site photos appear with supporting documents.')]
    for milestone in sorted(state['milestones'],key=lambda m:(not bool(m['target']) or m['target'].startswith('--'),m['target'] if m['target'] and not m['target'].startswith('--') else '',m['order'],m['title'].casefold())):
        progress=[x[1] for x in sorted(enumerate(milestone['progress']),key=lambda x:(x[1]['date'],x[1].get('time',''),x[1]['created_at'],x[0]))]
        latest=str(progress[-1]['percent'])+'%' if progress else 'Not recorded'
        story.append(paragraph(milestone['title'],sub))
        target, finish = milestone['target'], milestone['actual_finish']
        timing = 'Timing unknown'
        if target and finish and not target.startswith('--'):
            actual = finish[:7] if len(target)==7 else finish
            timing = 'Delayed' if actual>target else 'Early' if actual<target else 'On time'
        story.append(paragraph('Planned: '+date_label(target)+' | Actual start: '+date_label(milestone['actual_start'])+
                     ' | Actual finish: '+date_label(finish)+' | Status: '+milestone['status']+' | Latest: '+latest+' | '+timing))
        if milestone['notes']:story.append(paragraph('Notes: '+milestone['notes']))
        for entry in progress:
            story.append(paragraph(date_label(entry['date'])+((' '+entry['time']) if entry.get('time') else '')+' · '+str(entry['percent'])+'% · '+entry['description']+
                         ((' · '+entry['notes']) if entry['notes'] else '')+
                         ((' · '+str(len(entry['documents']))+' photo(s)') if entry['documents'] else '')))
    out=io.BytesIO()
    SimpleDocTemplate(out,pagesize=A4,leftMargin=45,rightMargin=45,topMargin=45,bottomMargin=45).build(story)
    return out.getvalue()
