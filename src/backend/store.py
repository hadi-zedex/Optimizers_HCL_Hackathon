"""Durable JSON records with atomic workflow and replay updates."""
import json
import sqlite3
from contextlib import contextmanager


class Store:
    def __init__(self, url):
        self.url = url
        self.postgres = url.startswith(("postgresql://", "postgres://"))
        if not self.postgres and not url.startswith("sqlite:///"):
            raise ValueError("DATABASE_URL must be a PostgreSQL URL or sqlite:/// path.")

    def connect(self):
        if self.postgres:
            import psycopg

            return psycopg.connect(self.url, connect_timeout=5)
        return sqlite3.connect(self.url.removeprefix("sqlite:///"), timeout=10)

    def initialize(self):
        with self.transaction(write=True) as records:
            records.execute(
                "CREATE TABLE IF NOT EXISTS records ("
                "kind TEXT NOT NULL, id TEXT NOT NULL, payload TEXT NOT NULL, PRIMARY KEY(kind, id))"
            )

    @contextmanager
    def transaction(self, *, write=False):
        conn = self.connect()
        records = Records(conn, "%s" if self.postgres else "?")
        try:
            if self.postgres:
                if write:
                    records.execute("SELECT pg_advisory_xact_lock(723512249)")
                else:
                    records.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
            else:
                records.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            yield records
            conn.commit()
        except BaseException:
            conn.rollback()
            raise
        finally:
            conn.close()


class Records:
    def __init__(self, conn, marker):
        self.conn = conn
        self.marker = marker

    def execute(self, sql, *values):
        return self.conn.execute(sql.replace("?", self.marker), values)

    def get(self, kind, key):
        row = self.execute("SELECT payload FROM records WHERE kind=? AND id=?", kind, key).fetchone()
        return json.loads(row[0]) if row else None

    def all(self, kind):
        rows = self.execute("SELECT payload FROM records WHERE kind=? ORDER BY id", kind)
        return [json.loads(row[0]) for row in rows]

    def put(self, kind, key, payload):
        self.execute(
            "INSERT INTO records VALUES (?, ?, ?) ON CONFLICT(kind,id) "
            "DO UPDATE SET payload=excluded.payload",
            kind, key, json.dumps(payload, ensure_ascii=False),
        )
