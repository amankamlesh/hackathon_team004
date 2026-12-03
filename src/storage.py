"""Versioned SQLite storage with explicit team boundaries and transactional upserts."""
import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from validation import validate_records


class Store:
    SOURCES = {'cases': 'case_id', 'bugs': 'bug_id', 'playbooks': 'playbook_id'}

    def __init__(self, path):
        self.path = str(path)
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as db:
            if db.execute('PRAGMA user_version').fetchone()[0] > 3:
                raise ValueError('Database schema is newer than this application')
            db.executescript('''
                CREATE TABLE IF NOT EXISTS records (
                    team TEXT NOT NULL, source TEXT NOT NULL, id TEXT NOT NULL,
                    payload TEXT NOT NULL, PRIMARY KEY(team, source, id));
                CREATE TABLE IF NOT EXISTS history (
                    id INTEGER PRIMARY KEY, team TEXT NOT NULL,
                    created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, payload TEXT NOT NULL);
                PRAGMA user_version=3;
                CREATE TABLE IF NOT EXISTS duplicate_links (
                    team TEXT NOT NULL, case_id TEXT NOT NULL, peer_id TEXT NOT NULL,
                    note TEXT NOT NULL, actor TEXT NOT NULL, created TEXT DEFAULT CURRENT_TIMESTAMP,
                    PRIMARY KEY(team,case_id,peer_id));
                CREATE TABLE IF NOT EXISTS feedback (
                    id INTEGER PRIMARY KEY, team TEXT NOT NULL, created TEXT DEFAULT CURRENT_TIMESTAMP,
                    payload TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS artifacts (
                    team TEXT NOT NULL, name TEXT NOT NULL, payload TEXT NOT NULL,
                    PRIMARY KEY(team,name));
                CREATE INDEX IF NOT EXISTS history_team ON history(team,id);
                CREATE INDEX IF NOT EXISTS feedback_team ON feedback(team,id);
            ''')

    @contextmanager
    def connect(self):
        connection = sqlite3.connect(self.path, timeout=30)
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    def upsert(self, team, source, records):
        validate_records(source, records)
        key = self.SOURCES[source]
        rows = []
        for record in records:
            if not isinstance(record.get(key), str) or not record[key].strip():
                raise ValueError(f'{key} must be a nonempty string')
            rows.append((team, source, record[key], json.dumps(record)))
        with self.connect() as db:
            existing = {row[0].casefold(): row[0] for row in db.execute('SELECT id FROM records WHERE team=? AND source=?', (team, source))}
            for _, _, record_id, _ in rows:
                if record_id.casefold() in existing and existing[record_id.casefold()] != record_id:
                    raise ValueError(f'ID differs only by case from existing record: {record_id}')
            db.executemany('INSERT INTO records VALUES (?,?,?,?) ON CONFLICT(team,source,id) DO UPDATE SET payload=excluded.payload', rows)
            db.execute('DELETE FROM artifacts WHERE team=? AND name IN (?,?)', (team, 'index', 'model'))
        return len(rows)

    def load(self, team):
        result = {source: [] for source in self.SOURCES}
        with self.connect() as db:
            for source, payload in db.execute('SELECT source,payload FROM records WHERE team=? ORDER BY id', (team,)):
                result[source].append(json.loads(payload))
        return result

    def record_history(self, team, result):
        with self.connect() as db:
            db.execute('INSERT INTO history(team,payload) VALUES (?,?)', (team, json.dumps(result)))

    def history(self, team):
        with self.connect() as db:
            return [{'id': row[0], 'created': row[1], 'result': json.loads(row[2])} for row in db.execute(
                'SELECT id,created,payload FROM history WHERE team=? ORDER BY id DESC LIMIT 50', (team,))]

    def artifact(self, team, name, value=None):
        with self.connect() as db:
            if value is not None:
                db.execute('INSERT INTO artifacts VALUES (?,?,?) ON CONFLICT(team,name) DO UPDATE SET payload=excluded.payload', (team, name, json.dumps(value)))
                return value
            row = db.execute('SELECT payload FROM artifacts WHERE team=? AND name=?', (team, name)).fetchone()
            return json.loads(row[0]) if row else None

    def add_feedback(self, team, entry):
        if entry.get('verdict') not in ('helpful', 'not_helpful', 'knowledge_gap', 'confirmed_fix'):
            raise ValueError('Invalid feedback verdict')
        with self.connect() as db:
            db.execute('INSERT INTO feedback(team,payload) VALUES (?,?)', (team, json.dumps(entry)))

    def feedback(self, team):
        with self.connect() as db:
            return [dict(json.loads(row[1]), feedback_id=row[0]) for row in db.execute('SELECT id,payload FROM feedback WHERE team=? ORDER BY id', (team,))]

    def import_json(self, team, directory):
        return {source: self.upsert(team, source, json.loads((Path(directory) / f'{source}.json').read_text(encoding='utf-8')))
                for source in self.SOURCES}

    def link_duplicates(self, team, case_id, peer_id, note, actor):
        if case_id == peer_id:
            raise ValueError('Choose two different open cases')
        if not isinstance(note, str) or not note.strip():
            raise ValueError('Provide the evidence for linking these cases')
        first, second = sorted((case_id, peer_id))
        with self.connect() as db:
            for key in (first, second):
                row = db.execute('SELECT payload FROM records WHERE team=? AND source=? AND id=?', (team, 'cases', key)).fetchone()
                if not row or json.loads(row[0]).get('status') not in ('open', 'active', 'in_progress'):
                    raise ValueError('Both cases must exist in this team and be open')
            db.execute('INSERT INTO duplicate_links(team,case_id,peer_id,note,actor) VALUES (?,?,?,?,?) ON CONFLICT(team,case_id,peer_id) DO UPDATE SET note=excluded.note, actor=excluded.actor', (team, first, second, note.strip(), actor))

    def duplicate_links(self, team):
        with self.connect() as db:
            return [dict(zip(('case_id', 'peer_id', 'note', 'actor', 'created'), row)) for row in db.execute('SELECT case_id,peer_id,note,actor,created FROM duplicate_links WHERE team=? ORDER BY created DESC', (team,))]
