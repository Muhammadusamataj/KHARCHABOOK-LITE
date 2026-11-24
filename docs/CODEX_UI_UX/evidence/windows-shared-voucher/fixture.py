"""Exercise the pinned voucher and receipt handlers inside a disposable fixture."""

import hashlib
from http.client import HTTPResponse
import io
import json
import os
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import uuid
from zipfile import ZipFile

from PIL import Image, ImageDraw


class InMemoryConnection:
    def __init__(self, payload):
        self.input = io.BytesIO(payload)
        self.output = io.BytesIO()

    def makefile(self, mode, *args):
        assert mode == 'rb'
        return self.input

    def sendall(self, chunk):
        self.output.write(chunk)


def exchange(app, method, path, payload=b'', mime='application/json', filename=None):
    raw = json.dumps(payload).encode() if isinstance(payload, dict) else payload
    filename_header = f'X-Filename: {filename}\r\n' if filename else ''
    head = (f'{method} {path} HTTP/1.1\r\nHost: 127.0.0.1\r\nX-KB: 1\r\n'
            f'Content-Type: {mime}\r\nContent-Length: {len(raw)}\r\n{filename_header}Connection: close\r\n\r\n')
    wire = InMemoryConnection(head.encode('ascii') + raw)
    app.Handler(wire, ('127.0.0.1', 0), SimpleNamespace(remote=False))
    response = HTTPResponse(InMemoryConnection(wire.output.getvalue()))
    response.begin()
    return response.status, response.headers, response.read()


def main(source, output, fixture_root):
    fixture_root.mkdir(parents=True, exist_ok=True)
    fixture = Path(tempfile.mkdtemp(prefix='synthetic-voucher-', dir=fixture_root)).resolve()
    os.environ['KHARCHABOOK_HOME'] = str(fixture)
    sys.path.insert(0, str(source.resolve(strict=True)))
    import app
    assert app.ROOT.resolve() == fixture and app.DB.resolve().parent == fixture
    assert app.alternative_databases() == ()
    app.setup()
    assert app.SAFE_MODE is None, app.SAFE_MODE
    output.mkdir(parents=True, exist_ok=True)
    records = []

    def record(case, expected, actual):
        assert expected == actual, (case, expected, actual)
        records.append({'case':case,'expected':expected,'actual':actual,'status':'PASS'})

    def api(method, path, payload=b''):
        status, _, content = exchange(app,method,path,payload)
        assert 200 <= status < 300, (path,status,content)
        return json.loads(content)

    def ledger():
        return api('GET',f'/api/ledger/{ledger_id}')

    ledger_id = api('POST','/api/ledgers',{'name':'Synthetic Shared Voucher','type':'plot','opening':10000})['id']
    group_id = uuid.uuid4().hex
    draft = {'ledger_id':ledger_id,'date':'2026-11-24','voucher':'SYN-V701','group':{'id':group_id},'lines':[
        {'description':'Synthetic cement','qty':24,'unit':'bag','rate':3200,'rate_basis':2,'amount':38400},
        {'description':'Synthetic transport','qty':1,'amount':2200},
    ]}
    batch = api('POST','/api/expenses/batch',draft)
    first, second = batch['ids']
    record('shared-voucher-saved', {'rows':2,'group_id':group_id}, {'rows':len(batch['ids']),'group_id':batch['group']['id']})
    replay = api('POST','/api/expenses/batch',draft)
    record('same-request-idempotent', {'ids':[first,second],'replayed':True}, {'ids':replay['ids'],'replayed':replay['replayed']})
    discount = {'mode':'percent','gross':5000,'value':'10'}
    other = api('POST','/api/expenses',{'ledger_id':ledger_id,'date':'2026-11-24','description':'Synthetic comparison',
                'voucher':'SYN-V7010','amount':4500,'discount':discount})['id']
    before = ledger()
    row_map = {row['id']:row for row in before['items']}
    matches = [row['id'] for row in before['items'] if app.store.search_matcher('voucher:SYN-V701')(row)]
    record('exact-voucher-search', sorted([first,second]), sorted(matches))
    record('rate-basis-and-unit', {'qty':24,'unit':'bag','rate':3200,'rate_basis':2,'amount':38400},
           {key:row_map[first][key] for key in ('qty','unit','rate','rate_basis','amount')})
    record('discount-net-and-register-total', {'gross':5000,'discount':500,'net':4500,'total':55100},
           {**{key:row_map[other]['discount'][key] for key in ('gross','discount','net')},'total':before['total']})

    photo = Image.new('RGB',(540,250),'#f4efe0')
    draw = ImageDraw.Draw(photo)
    draw.rectangle((0,0,540,25),fill='#106251')
    draw.text((28,61),'SYNTHETIC SHARED VOUCHER',fill='#213a35',font_size=20)
    draw.text((28,111),'SYN-V701   |   Cement and transport',fill='#213a35',font_size=17)
    draw.text((28,156),'Voucher total: Rs 40,600',fill='#213a35',font_size=17)
    buffer = io.BytesIO()
    photo.save(buffer,'PNG')
    original = buffer.getvalue()
    digest = hashlib.sha256(original).hexdigest()
    status, _, content = exchange(app,'POST',f'/api/purchase-group/{group_id}/bill',original,'image/png','synthetic-v701.png')
    assert status == 201, (status,content)
    attachment = json.loads(content)
    attachment_id = attachment['id']
    linked = {eid:[item['id'] for item in api('GET',f'/api/expense/{eid}/attachments')['items']] for eid in (first,second,other)}
    record('one-original-linked-to-both-voucher-lines', {first:[attachment_id],second:[attachment_id],other:[]},linked)
    status, headers, content = exchange(app,'GET',f'/api/attachment/{attachment_id}')
    record('original-preview-exact-bytes', {'status':200,'mime':'image/png','sha256':digest,'same_bytes':True},
           {'status':status,'mime':headers.get_content_type(),'sha256':hashlib.sha256(content).hexdigest(),'same_bytes':content==original})
    (output/'synthetic-voucher-receipt.png').write_bytes(content)
    status, _, content = exchange(app,'GET',f'/export.receipts.zip?ledger={ledger_id}')
    assert status == 200, (status,content)
    with ZipFile(io.BytesIO(content)) as archive:
        pngs = [name for name in archive.namelist() if name.endswith('.png')]
        assert len(pngs) == 1, pngs
        record('receipt-export-deduplicates-shared-file', {'files':1,'same_bytes':True}, {'files':len(pngs),'same_bytes':archive.read(pngs[0])==original})
    after = ledger()
    fields = ('id','voucher','description','qty','rate','rate_basis','unit','amount','discount')
    record('receipt-operations-preserve-voucher-and-financial-fields',
           [{key:row.get(key) for key in fields} for row in before['items']],
           [{key:row.get(key) for key in fields} for row in after['items']])
    renderer = {'ledgerId':ledger_id,'attachmentId':attachment_id,'groupId':group_id,'expenseIds':[first,second],
                'summary':api('GET','/api/summary'),'ledger':after,
                'group':api('GET',f'/api/purchase-group/{group_id}'),
                'meta':api('GET',f'/api/meta?ledger={ledger_id}')}
    (output/'renderer-fixture.json').write_text(json.dumps(renderer,ensure_ascii=False)+'\n',encoding='utf-8')
    data = {'source':'93eaff01960aaf100a8b33d3d899e3c8eacf5a22','app_version':app.VERSION,'pass':len(records),'fixture':'in-process request bytes, workspace-local SQLite and attachments','results':records}
    (output/'results.json').write_text(json.dumps(data,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
    print(json.dumps(data,ensure_ascii=False))


if __name__ == '__main__':
    main(*(Path(value) for value in sys.argv[1:4]))
