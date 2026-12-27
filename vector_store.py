"""Local, rebuildable vector index. SQLite remains the source of truth."""
import hashlib
import sqlite3
from array import array
from contextlib import contextmanager

import sqlite_vec


class VectorStore:
    def __init__(self, path):
        self.path = str(path)
        self.current = {}
        with self.connect() as db:
            db.execute("CREATE VIRTUAL TABLE IF NOT EXISTS passages USING vec0(embedding float[384] distance_metric=cosine, source text partition key, +label text, +body text)")
            db.execute("CREATE TABLE IF NOT EXISTS indexed_sources (source TEXT PRIMARY KEY, digest TEXT NOT NULL)")

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=8)
        try:
            db.enable_load_extension(True)
            try:
                sqlite_vec.load(db)
            finally:
                db.enable_load_extension(False)
            with db:
                yield db
        finally:
            db.close()

    def sync(self, name, data):
        rows, vectors = data
        if vectors and (len(rows) != len(vectors) or any(len(v) != 384 for v in vectors)):
            raise ValueError("Unsupported or incomplete embedding index")
        digest = hashlib.sha256()
        for (label, body, _), vec in zip(rows, vectors):
            for value in (label.encode(), body.encode(), vec.tobytes()):
                digest.update(len(value).to_bytes(8, "little"))
                digest.update(value)
        signature = digest.hexdigest()
        with self.connect() as db:
            old = db.execute("SELECT digest FROM indexed_sources WHERE source=?", (name,)).fetchone()
            if not old or old[0] != signature:
                db.execute("DELETE FROM passages WHERE source=?", (name,))
                db.executemany("INSERT INTO passages(source,label,body,embedding) VALUES(?,?,?,?)",
                               [(name, label, body, vec.tobytes()) for (label, body, _), vec in zip(rows, vectors)])
                db.execute("INSERT OR REPLACE INTO indexed_sources(source,digest) VALUES(?,?)", (name, signature))
        self.current[name] = data

    def remove(self, name):
        with self.connect() as db:
            db.execute("DELETE FROM passages WHERE source=?", (name,))
            db.execute("DELETE FROM indexed_sources WHERE source=?", (name,))
        self.current.pop(name, None)

    def reconcile(self, docs):
        with self.connect() as db:
            indexed = [row[0] for row in db.execute("SELECT source FROM indexed_sources")]
        for name in indexed:
            if name not in docs:
                self.remove(name)
        for name, data in docs.items():
            self.sync(name, data)

    def search(self, name, data, query, limit=20):
        if self.current.get(name) is not data:
            raise ValueError("Vector index is out of date")
        if len(query) != 384:
            raise ValueError("Embedding dimensions do not match")
        with self.connect() as db:
            found = db.execute("SELECT label,body,distance FROM passages WHERE embedding MATCH ? AND k = ? AND source = ? ORDER BY distance", (array("f", query).tobytes(), limit, name)).fetchall()
        return [(label, body, 1.0-distance) for label, body, distance in found]
