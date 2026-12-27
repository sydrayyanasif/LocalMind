"""LocalMind's local index. Only extracted passages, embeddings and chat records persist."""
import hashlib
import json
import sqlite3
import time
from array import array
from pathlib import Path
from contextlib import contextmanager
import app


class Store:
    def __init__(self, path):
        self.versions = {}
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS notes(
              id INTEGER PRIMARY KEY AUTOINCREMENT, body TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS sources(
              name TEXT PRIMARY KEY, passages TEXT NOT NULL, vectors BLOB NOT NULL);
            CREATE TABLE IF NOT EXISTS turns(
              id INTEGER PRIMARY KEY, chat TEXT NOT NULL, question TEXT NOT NULL,
              created INTEGER NOT NULL, payload TEXT NOT NULL);
            CREATE INDEX IF NOT EXISTS by_chat ON turns(chat,id);
            """)

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=8)
        try:
            db.execute("PRAGMA secure_delete=ON")
            with db:
                yield db
        finally:
            db.close()

    def add(self, name, rows, vectors):
        passages = json.dumps([(label, body) for label, body, _ in rows], ensure_ascii=False)
        data = b"".join(v.tobytes() for v in vectors)
        with self.connect() as db:
            try:
                db.execute("INSERT INTO sources VALUES(?,?,?)", (name, passages, data))
            except sqlite3.IntegrityError:
                raise ValueError("This file is already saved. Refresh the library.") from None

        self.versions[name] = hashlib.sha256(passages.encode()).hexdigest()

    def load(self):
        sources = {}
        with self.connect() as db:
            for name, passages, data in db.execute("SELECT * FROM sources ORDER BY rowid"):
                rows = []
                for label, body in json.loads(passages):
                    counts = app.terms(body)
                    if name.lower().endswith((".xlsx", ".xls")):
                        counts.update(app.terms(label.partition(" / ")[2].rpartition(" row ")[0]))
                    rows.append((label, body, counts))
                width = len(data) // len(rows)
                vectors = [array("f", data[i:i+width]) for i in range(0,len(data),width)] if width else []
                sources[name] = rows, vectors
                self.versions[name] = hashlib.sha256(passages.encode()).hexdigest()
        return sources

    def remove(self, name):
        with self.connect() as db:
            db.execute("DELETE FROM sources WHERE name=?", (name,))

        self.versions.pop(name, None)

    def context(self, chat, names):
        """Scope follow-ups to unchanged indexed content, including after restart."""
        versions = {n: self.versions[n] for n in names if n in self.versions}
        turns = self.history(chat, recent=True)
        for i in range(len(turns)-1, -1, -1):
            if turns[i].get("source_versions", {}) != versions:
                return versions, turns[i+1:]
        return versions, turns

    def save(self, chat, turn):
        with self.connect() as db:
            db.execute("INSERT INTO turns(chat,question,created,payload) VALUES(?,?,?,?)",
                       (chat, turn["q"], int(time.time()), json.dumps(turn, ensure_ascii=False)))

    def chats(self):
        with self.connect() as db:
            rows = db.execute("""SELECT chat, question, total, updated FROM turns JOIN
                (SELECT min(id) AS first, count(*) AS total, max(id) AS last, max(created) AS updated
                FROM turns GROUP BY chat) ON turns.id=first ORDER BY last DESC""")
            return [dict(id=c,title=q[:90],count=n,updated=t) for c,q,n,t in rows]

    def history(self, chat, recent=False):
        with self.connect() as db:
            sql = "SELECT payload FROM turns WHERE chat=? ORDER BY id "
            sql += "DESC LIMIT 100" if recent else "ASC"
            turns = [json.loads(row[0]) for row in db.execute(sql,(chat,))]
            return turns[::-1] if recent else turns

    def delete_chat(self, chat):
        with self.connect() as db:
            db.execute("DELETE FROM turns WHERE chat=?", (chat,))

    def notes(self):
        with self.connect() as db:
            return [dict(id=i,body=body) for i,body in db.execute(
                "SELECT id,body FROM notes ORDER BY id DESC")]

    def write_note(self, body, note_id=None):
        if not isinstance(body,str) or not 1 <= len(body.strip()) <= 500:
            raise ValueError("Write a memory between 1 and 500 characters.")
        with self.connect() as db:
            if note_id is None:
                db.execute("INSERT INTO notes(body) VALUES(?)",(body.strip(),))
            elif not db.execute("UPDATE notes SET body=? WHERE id=?",(body.strip(),note_id)).rowcount:
                raise ValueError("This memory is no longer available.")

    def forget_note(self, note_id):
        with self.connect() as db:
            db.execute("DELETE FROM notes WHERE id=?",(note_id,))
