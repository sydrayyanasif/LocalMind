import sqlite3
from array import array
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from storage import Store, EMBEDDING

class CacheTests(unittest.TestCase):
    def test_versions(self):
        with TemporaryDirectory() as d:
            path=Path(d)/"test.db"
            with sqlite3.connect(path) as conn:
                conn.execute("CREATE TABLE sources(name TEXT PRIMARY KEY, passages TEXT, vectors BLOB)")
                conn.execute("INSERT INTO sources VALUES('old','[[\"one\",\"text\"]]',X'AB')")
            conn.close()
            self.assertFalse(Store(path).load()["old"][1])
            Store(path).add("test",[("one","text",{})],[array("f",[.1]*384)])
            self.assertTrue(Store(path).load()["test"][1])
            with patch.dict(EMBEDDING,model="different"):
                self.assertFalse(Store(path).load()["test"][1])
            with Store(path).connect() as db:
                db.execute("UPDATE sources SET vectors=X'AB'")
            rows,vec=Store(path).load()["test"]
            self.assertEqual(rows[0][1],"text")
            self.assertFalse(vec)
