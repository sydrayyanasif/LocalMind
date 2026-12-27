import tempfile
import unittest
from array import array
from pathlib import Path
from unittest.mock import patch

from vector_store import VectorStore
import studio


def vec(first, second):
    return array("f", [first, second] + [0] * 382)


class VectorStoreTests(unittest.TestCase):
    def test_migration_selection_restart_and_removal(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "vectors.sqlite3"
            a = ([('a.pdf / page 1', 'alpha', {}), ('a.pdf / page 2', 'beta', {})], [vec(1, 0), vec(0, 1)])
            b = ([('b.pdf / page 1', 'private', {})], [vec(1, 0)])
            index = VectorStore(path)
            index.reconcile({'a.pdf': a, 'b.pdf': b})
            hits = index.search('a.pdf', a, vec(1, 0))
            self.assertEqual(hits[0][1], 'alpha')
            self.assertNotIn('private', str(hits))
            with self.assertRaises(ValueError):
                index.search('a.pdf', b, vec(1, 0))
            index = VectorStore(path)
            index.reconcile({'a.pdf': a})
            self.assertEqual(index.search('a.pdf', a, vec(1, 0))[0][1], 'alpha')
            with index.connect() as db:
                self.assertEqual(db.execute("SELECT count(*) FROM indexed_sources WHERE source='b.pdf'").fetchone()[0], 0)
            index.remove('a.pdf')
            with index.connect() as db:
                self.assertEqual(db.execute('SELECT count(*) FROM passages').fetchone()[0], 0)

    def test_modified_content_and_invalid_vectors(self):
        with tempfile.TemporaryDirectory() as folder:
            index = VectorStore(Path(folder) / 'vectors.sqlite3')
            old = ([('a', 'old', {})], [vec(1, 0)])
            new = ([('a', 'new', {})], [vec(0, 1)])
            index.sync('a.pdf', old)
            index.sync('a.pdf', new)
            self.assertEqual(index.search('a.pdf', new, vec(0, 1))[0][1], 'new')
            with self.assertRaises(ValueError):
                index.sync('a.pdf', ([('a', 'invalid', {})], [array('f', [1])]))

    def test_search_uses_index_and_respects_selected_files(self):
        with tempfile.TemporaryDirectory() as folder:
            index = VectorStore(Path(folder) / 'vectors.sqlite3')
            a = ([('a.pdf / page 1', 'Library opening hours', studio.app.terms('Library opening hours'))], [vec(1, 0)])
            b = ([('b.pdf / page 1', 'Private salary', studio.app.terms('Private salary'))], [vec(1, 0)])
            index.reconcile({'a.pdf': a, 'b.pdf': b})
            with patch.dict(studio.docs, {'a.pdf': a, 'b.pdf': b}, clear=True), patch.object(studio, 'vector_index', index), patch.object(studio, 'vectors', return_value=[vec(1, 0)]):
                result = studio.query(dict(mode='search', names=['a.pdf'], q='opening'))
                self.assertEqual(result['hits'], [('a.pdf / page 1', 'Library opening hours')])
