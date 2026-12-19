"""Project File document policies: a healthy stored file is reported available by its real extension."""
import unittest

from test_backend import Env
from test_v23 import jpeg, png


class ProjectFilePolicy(unittest.TestCase):
    def setUp(self):
        self.e = Env('project-file')
        self.addCleanup(self.e.close)
        self.lid = self.e.post('/api/ledgers', {'name': 'Docs', 'type': 'general'})[1]['id']

    def test_jpeg_document_is_not_reported_missing(self):
        src = self.e.home / 'photo.jpeg'
        src.write_bytes(jpeg())
        st, doc, _ = self.e.upload(
            '/api/project-file/upload?ledger=' + self.lid + '&title=Site%20photo&kind=other', src, 'photo.jpeg')
        self.assertIn(st, (200, 201), doc)
        st, data, _ = self.e.get('/api/project-file?ledger=' + self.lid)
        self.assertEqual(st, 200, data)
        row = next(d for d in data['documents'] if d['id'] == doc['id'])
        self.assertEqual(row['file_state'], 'available',
                         'a .jpeg is stored as .jpeg; the check must not guess .jpg from the mime type')

    def test_missing_original_is_still_reported(self):
        src = self.e.home / 'photo.png'
        src.write_bytes(png())
        st, doc, _ = self.e.upload(
            '/api/project-file/upload?ledger=' + self.lid + '&title=Broken&kind=other', src, 'photo.png')
        self.assertIn(st, (200, 201), doc)
        for f in (self.e.home / 'Attachments').glob('??/*'):
            f.unlink()
        st, data, _ = self.e.get('/api/project-file?ledger=' + self.lid)
        row = next(d for d in data['documents'] if d['id'] == doc['id'])
        self.assertEqual(row['file_state'], 'missing or damaged')


if __name__ == '__main__':
    unittest.main()
