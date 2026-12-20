"""Инициализация БД и вспомогательные функции доступа к SQLite."""
import os
import sqlite3
from datetime import datetime

DB_PATH = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "data", "study.db"
)

SCHEMA = """
CREATE TABLE IF NOT EXISTS dct_groupList (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    update_date  TEXT NOT NULL,
    deleted      INTEGER NOT NULL DEFAULT 0,
    groupName    TEXT NOT NULL,
    startYear    INTEGER NOT NULL,
    isFull       INTEGER NOT NULL DEFAULT 1,
    note         TEXT
);

CREATE TABLE IF NOT EXISTS dct_group (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    update_date     TEXT NOT NULL,
    deleted         INTEGER NOT NULL DEFAULT 0,
    group_id        INTEGER NOT NULL REFERENCES dct_groupList(id),
    subgroupNumber  INTEGER NOT NULL CHECK(subgroupNumber BETWEEN 0 AND 16)
);

CREATE TABLE IF NOT EXISTS dct_disc (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    update_date  TEXT NOT NULL,
    deleted      INTEGER NOT NULL DEFAULT 0,
    discName     TEXT NOT NULL,
    stageYear    INTEGER NOT NULL CHECK(stageYear BETWEEN 1 AND 6),
    note         TEXT
);

CREATE TABLE IF NOT EXISTS dct_work (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    update_date      TEXT NOT NULL,
    deleted          INTEGER NOT NULL DEFAULT 0,
    disc_id          INTEGER NOT NULL REFERENCES dct_disc(id),
    workName         TEXT NOT NULL,
    workDescription  TEXT,
    note             TEXT
);

CREATE TABLE IF NOT EXISTS dct_student (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    update_date  TEXT NOT NULL,
    deleted      INTEGER NOT NULL DEFAULT 0,
    family       TEXT NOT NULL,
    name         TEXT NOT NULL,
    sename       TEXT,
    group_id     INTEGER NOT NULL REFERENCES dct_groupList(id),
    subgroup_id  INTEGER NOT NULL DEFAULT 0,
    budgetForm   INTEGER NOT NULL DEFAULT 1,
    vkLink       TEXT,
    gitLink      TEXT,
    note         TEXT
);

CREATE TABLE IF NOT EXISTS educationProcces (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    update_date  TEXT NOT NULL,
    deleted      INTEGER NOT NULL DEFAULT 0,
    student_id   INTEGER NOT NULL REFERENCES dct_student(id),
    work_id      INTEGER NOT NULL REFERENCES dct_work(id),
    grad         INTEGER,
    dateGrad     TEXT,
    note         TEXT
);
"""


def now_str() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def get_connection() -> sqlite3.Connection:
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def _migrate_if_needed(conn: sqlite3.Connection) -> None:
    """Пересоздаёт таблицы, если схема устарела (без dct_student.subgroup_id)."""
    try:
        rows = conn.execute("PRAGMA table_info(dct_student)").fetchall()
    except sqlite3.Error:
        return
    if not rows:
        return
    col_names = [r["name"] for r in rows]
    if "subgroup_id" in col_names:
        return
    print("⚠ Старая схема БД (без dct_student.subgroup_id) — пересоздаём.")
    conn.executescript("""
        DROP TABLE IF EXISTS educationProcces;
        DROP TABLE IF EXISTS dct_student;
        DROP TABLE IF EXISTS dct_work;
        DROP TABLE IF EXISTS dct_disc;
        DROP TABLE IF EXISTS dct_group;
        DROP TABLE IF EXISTS dct_groupList;
    """)
    conn.commit()


def _migrate_student_subgroups(conn: sqlite3.Connection) -> None:
    """Привязывает студентов с subgroup_id=0 к базовой записи их группы."""
    try:
        rows = conn.execute(
            "SELECT id, group_id FROM dct_student "
            "WHERE subgroup_id=0 AND deleted=0").fetchall()
    except sqlite3.Error:
        return
    if not rows:
        return
    changed = False
    for r in rows:
        base = conn.execute(
            "SELECT id FROM dct_group WHERE group_id=? AND deleted=0 "
            "AND subgroupNumber=0 ORDER BY id LIMIT 1",
            (r["group_id"],)).fetchone()
        if base:
            conn.execute(
                "UPDATE dct_student SET subgroup_id=? WHERE id=?",
                (base["id"], r["id"]))
            changed = True
    if changed:
        conn.commit()


def init_db() -> None:
    conn = get_connection()
    try:
        _migrate_if_needed(conn)
        conn.executescript(SCHEMA)
        conn.commit()
        _migrate_student_subgroups(conn)
    finally:
        conn.close()


def execute(query: str, params: tuple = ()) -> int:
    conn = get_connection()
    try:
        cur = conn.execute(query, params)
        conn.commit()
        return cur.lastrowid
    finally:
        conn.close()


def fetch(query: str, params: tuple = ()) -> list:
    conn = get_connection()
    try:
        return [dict(r) for r in conn.execute(query, params).fetchall()]
    finally:
        conn.close()


def fetch_one(query: str, params: tuple = ()):
    conn = get_connection()
    try:
        row = conn.execute(query, params).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()