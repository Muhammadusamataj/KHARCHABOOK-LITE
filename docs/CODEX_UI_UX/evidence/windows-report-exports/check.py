"""Verify the pinned application report output with an isolated HTTP byte fixture."""

import hashlib
from http.client import HTTPResponse
import io
import json
import os
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import urlencode

from openpyxl import load_workbook
from pypdf import PdfReader
import pymupdf


SOURCE = '93eaff01960aaf100a8b33d3d899e3c8eacf5a22'
ROWS = [
    ('2026-10-10', 'Site preparation', 12800, 'expense'),
    ('2026-11-04', 'Cement delivery', 38400, 'expense'),
    ('2026-11-10', 'Transport to site', 7600, 'expense'),
    ('2026-11-21', 'Materials returned', 2500, 'adjustment'),
]


class ByteConnection:
    def __init__(self, incoming):
        self.incoming = incoming
        self.outgoing = io.BytesIO()

    def makefile(self, mode, *args):
        assert mode == 'rb'
        return io.BytesIO(self.incoming)

    def sendall(self, data):
        self.outgoing.write(data)


def request(app, path, data=None):
    body = json.dumps(data).encode() if data is not None else b''
    method = 'POST' if data is not None else 'GET'
    headers = (f'{method} {path} HTTP/1.1\r\nHost: 127.0.0.1\r\nX-KB: 1\r\n'
               f'Content-Type: application/json\r\nContent-Length: {len(body)}\r\nConnection: close\r\n\r\n')
    exchange = ByteConnection(headers.encode('ascii') + body)
    app.Handler(exchange, ('127.0.0.1', 0), SimpleNamespace(remote=False))
    response = HTTPResponse(ByteConnection(exchange.outgoing.getvalue()))
    response.begin()
    return response.status, response.headers, response.read()


def read_json(base, path, data=None):
    status, _, content = request(base, path, data)
    assert 200 <= status < 300, (path, status, content)
    return json.loads(content)


def inspect_pdf(content):
    assert content.startswith(b'%PDF-')
    pages = PdfReader(io.BytesIO(content)).pages
    return {'pages': len(pages), 'text': ' '.join(' '.join(page.extract_text().split()) for page in pages)}


def render_pdf(content, output):
    with pymupdf.open(stream=content, filetype='pdf') as document:
        document[0].get_pixmap(matrix=pymupdf.Matrix(1.5, 1.5), alpha=False).save(output)


def inspect_xlsx(content, kind):
    book = load_workbook(io.BytesIO(content), read_only=True, data_only=False)
    try:
        sheet = book['Expense Ledger']
        header_row, description, amount, closing = (2, 3, 6, 7) if kind == 'plot' else (1, 2, 3, 4)
        columns = [sheet.cell(header_row, col).value for col in range(1, closing + 1)]
        rows = []
        for cells in sheet.iter_rows(min_row=header_row + 1, max_col=closing, values_only=True):
            if cells[description - 1]:
                rows.append({'description': cells[description - 1], 'credit': cells[amount - 1],
                             'debit': cells[4] if kind == 'plot' else None, 'balance': cells[closing - 1]})
        return {'columns': columns, 'rows': rows, 'period_note': sheet.cell(header_row, closing + 2).value}
    finally:
        book.close()


def main(source, output, scratch):
    source = source.resolve(strict=True)
    scratch.mkdir(parents=True, exist_ok=True)
    workspace = Path(tempfile.mkdtemp(prefix='report-export-', dir=scratch)).resolve()
    downloads = workspace / 'saved-files'
    downloads.mkdir()
    os.environ['KHARCHABOOK_HOME'] = str(workspace)
    sys.path.insert(0, str(source))
    import app
    assert app.ROOT.resolve() == workspace
    assert app.DB.resolve().parent == workspace
    assert app.alternative_databases() == ()
    app.downloads_dir = lambda: downloads
    app.setup()
    assert app.SAFE_MODE is None, app.SAFE_MODE

    base = app
    output.mkdir(parents=True, exist_ok=True)
    results = []

    def record(case, expected, actual, ok=True):
        result = {'case': case, 'expected': expected, 'actual': actual, 'status': 'PASS' if ok else 'FAIL'}
        results.append(result)
        print(json.dumps(result, ensure_ascii=False), flush=True)

    try:
        plot = read_json(base, '/api/ledgers', {'name': 'Synthetic Plot', 'type': 'plot', 'opening': 50000})['id']
        general = read_json(base, '/api/ledgers', {'name': 'Synthetic General', 'type': 'general', 'opening': 12000})['id']
        for number, (date, description, amount, direction) in enumerate(ROWS, 1):
            read_json(base, '/api/expenses', {'ledger_id': plot, 'date': date, 'description': description,
                                            'amount': amount, 'direction': direction, 'voucher': f'SYN-{number:03}'})
        ids = {'plot': plot, 'general': general}
        before = {key: read_json(base, '/api/ledger/' + value) for key, value in ids.items()}
        for label, ledger, start, end, carry, period_rows, close in [
            ('november', 'plot', '2026-11-01', '2026-11-30', 62800, 3, 106300),
            ('zero-entry-period', 'plot', '2026-12-01', '2026-12-31', 106300, 0, 106300),
            ('empty-register', 'general', '2026-12-01', '2026-12-31', 12000, 0, 12000),
        ]:
            query = {'ledger': ids[ledger], 'from': start, 'to': end}
            status, headers, pdf = request(base, '/export.pdf?' + urlencode({**query, 'inline': '1'}))
            assert status == 200 and headers.get_content_type() == 'application/pdf'
            info = inspect_pdf(pdf)
            text = info['text']
            assert f'{carry:,}' in text and f'{close:,}' in text
            expected_names = [row[1] for row in ROWS[1:]] if period_rows else []
            assert all(name in text for name in expected_names)
            assert 'Site preparation' not in text
            assert ('No transactions in this period.' in text) == (period_rows == 0)
            assert 'inline' in headers['Content-Disposition'].lower()
            if period_rows:
                assert '2,500' in text and '43,500' in text
            record(f'{label}-pdf', {'carry': carry, 'closing': close, 'period_rows': period_rows},
                   {**info, 'sha256': hashlib.sha256(pdf).hexdigest()})
            render_pdf(pdf, output / f'{label}-pdf.png')

            status, headers, xlsx = request(base, '/export.xlsx?' + urlencode(query))
            assert status == 200 and xlsx.startswith(b'PK')
            table = inspect_xlsx(xlsx, ledger)
            expected_columns = ['Date','Voucher no.','Discription','Qty','Dr','Cr','Total Amount'] if ledger == 'plot' else ['DATE','DISCRIPTION','AMOUNT','TOTAL']
            assert table['columns'] == expected_columns
            statement = table['rows']
            assert len(statement) == period_rows + 1
            assert statement[0] == {'description': 'Brought forward', 'credit': None, 'debit': None, 'balance': carry}
            assert [row['description'] for row in statement[1:]] == expected_names
            assert carry + sum((row['credit'] or 0) - (row['debit'] or 0) for row in statement[1:]) == close
            if period_rows:
                assert statement[-1]['debit'] == 2500 and statement[-1]['credit'] is None
                assert statement[-1]['balance'] == '=G$3+SUM(F$4:F6)-SUM(E$4:E6)'
            record(f'{label}-xlsx', {'carry': carry, 'closing': close, 'period_rows': period_rows},
                   {**table, 'sha256': hashlib.sha256(xlsx).hexdigest()})

        valid = {'ledger':plot, 'from':'2026-11-01', 'to':'2026-11-30'}
        for kind in ('pdf', 'xlsx'):
            saved = read_json(base, '/api/export/save', {'kind':kind, **valid})
            file = Path(saved['path']).resolve(strict=True)
            assert file.parent == downloads and file.suffix == '.' + kind
            data = file.read_bytes()
            parsed = inspect_pdf(data) if kind == 'pdf' else inspect_xlsx(data,'plot')
            assert parsed.get('pages', 1) > 0 if kind == 'pdf' else parsed['rows'][0]['balance'] == 62800
            record(f'disposable-save-{kind}', {'folder':'fixture saved-files', 'kind':kind},
                   {'isolated':True, 'file':file.name, 'bytes':len(data), 'sha256':hashlib.sha256(data).hexdigest()})

        reversed_dates = {'ledger':plot, 'from':'2026-12-01', 'to':'2026-11-30'}
        for kind in ('pdf', 'xlsx'):
            status, headers, content = request(base, f'/export.{kind}?' + urlencode(reversed_dates))
            actual = {'status':status, 'content_type':headers.get_content_type()}
            if status == 200:
                actual['document'] = inspect_pdf(content) if kind == 'pdf' else inspect_xlsx(content,'plot')
                if kind == 'pdf':
                    render_pdf(content, output / 'reversed-period-pdf.png')
            record(f'reversed-period-{kind}', {'rejects_invalid_range':True}, actual, 400 <= status < 500)

        after = {key: read_json(base, '/api/ledger/' + value) for key, value in ids.items()}
        assert after == before
        record('ledger-integrity-after-exports', {'plot':4,'general':0,'rows_unchanged':True},
               {'plot':len(after['plot']['items']),'general':len(after['general']['items']),'rows_unchanged':True})
    except Exception:
        print(json.dumps({'partial_checks':len(results)}),flush=True)
        raise

    passed = sum(item['status'] == 'PASS' for item in results)
    summary = {'source':SOURCE,'version':app.VERSION,'pass':passed,'fail':len(results)-passed,'checks':len(results),
               'fixture':'in-process HTTP request/response bytes, workspace-local data and downloads'}
    (output / 'results.json').write_text(json.dumps({'summary':summary,'results':results},indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
    print(json.dumps({'summary':summary}),flush=True)
    return int(summary['fail'] > 0)


if __name__ == '__main__':
    raise SystemExit(main(*(Path(value) for value in sys.argv[1:4])))
