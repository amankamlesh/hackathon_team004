import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from storage import Store

class StorageTests(unittest.TestCase):
    def test_isolation_and_upsert(self):
        with tempfile.TemporaryDirectory() as directory:
            store = Store(Path(directory) / 'test.db')
            store.upsert('a', 'cases', [{'case_id': 'C', 'symptoms': 'old'}])
            store.upsert('a', 'cases', [{'case_id': 'C', 'symptoms': 'new'}])
            self.assertEqual(store.load('a')['cases'], [{'case_id': 'C', 'symptoms': 'new'}])
            self.assertEqual(store.load('b')['cases'], [])
            store.record_history('a', {'novel_issue': True})
            self.assertEqual(store.history('b'), [])
            self.assertTrue(store.history('a')[0]['result']['novel_issue'])

if __name__ == '__main__':
    unittest.main()
