import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import index_pdf as adapter
import paper_replication as harness


class CropRegistryTests(unittest.TestCase):
    def test_mixed_review_reindex_and_copy_check(self):
        with tempfile.TemporaryDirectory() as tmp:
            case = Path(tmp).resolve()
            pdf = case / 'paper/task_paper.pdf'
            pdf.parent.mkdir()
            pdf.write_bytes(b'PDF fixture')
            digest = harness.file_checksum(pdf)
            harness.write_json(case / 'paper_manifest.json', {
                'source_mode': 'pdf-only', 'source': {'checksum': digest,
                                                      'location': str(pdf)}})
            out = case / 'artifacts/paper_figures/extraction-01'
            out.mkdir(parents=True)
            items = []
            for label in ('fig-01', 'table-01'):
                path = out / (label + '.png')
                path.write_bytes(label.encode())
                items.append({'id': label, 'page': 1, 'file': path.name,
                              'sha256': harness.file_checksum(path)})
            manifest = out / 'manifest.json'
            manifest.write_text(json.dumps({'pdf_sha256': digest, 'items': items}))
            adapter.register_crops(case, manifest, ['table-01'])
            self.assertEqual(len(harness.hash_registry(case)), 1)
            adapter.register_crops(case, manifest)
            with patch.object(harness, 'render_paper_pages',
                              return_value={'rendered_pages': ['page.png']}):
                adapter.index(case)
            self.assertEqual(len(adapter.asset_index(case, digest)['figure_assets']), 2)
            for item in items:
                candidate = case / 'candidate.png'
                candidate.write_bytes((out / item['file']).read_bytes())
                errors = harness.matched_row_errors(case, {
                    'target_id': item['id'], 'output_path': candidate.name})
                self.assertTrue(any('artifact hash matches' in e for e in errors))
            (out / items[0]['file']).write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError, 'checksum mismatch'):
                adapter.register_crops(case, manifest)
            manifest.write_text(json.dumps({'pdf_sha256': 'wrong', 'items': items}))
            with self.assertRaisesRegex(ValueError, 'matching extraction'):
                adapter.register_crops(case, manifest)
