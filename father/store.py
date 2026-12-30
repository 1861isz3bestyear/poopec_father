"""Append observations at receipt and retain exchange event times."""
import json
import os
import sqlite3
import time
from functools import lru_cache
from pathlib import Path

ROOT = Path(os.environ.get("FATHER_STATE", Path.home() / ".local/state/poopec_father"))

@lru_cache
def connection():
    ROOT.mkdir(mode=0o700, exist_ok=True, parents=True)
    db = sqlite3.connect(ROOT / "observations.sqlite", timeout=15, isolation_level=None)
    db.execute("pragma journal_mode=WAL")
    db.execute("create table if not exists observation (id integer primary key, source text, event real, received real, value text)")
    db.execute("create index if not exists by_source on observation(source,id)")
    return db

def publish(source, event, value):
    connection().execute("insert into observation(source,event,received,value) values (?,?,?,?)",
                         (source, event, time.time(), json.dumps(value, allow_nan=False)))

def latest(source):
    row = connection().execute("select event,value from observation where source=? order by id desc limit 1", (source,)).fetchone()
    return (row[0], json.loads(row[1])) if row else (0, None)
