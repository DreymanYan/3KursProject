"""Работа с базой данных SQLite: схема, миграции, низкоуровневые запросы."""
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime

DB_PATH = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "data", "study.db")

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
    gradeType    TEXT NOT NULL DEFAULT 'numeric',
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

CREATE TABLE IF NOT EXISTS education_process (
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


def now_str():
    """Текущая дата-время в формате БД."""
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def get_connection():
    """Открыть соединение с включёнными внешними ключами."""
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


@contextmanager
def db_session():
    """Транзакция: commit при успехе, rollback при исключении."""
    conn = get_connection()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


# ---------------------------------------------------------------
#  Вспомогательные функции для миграций
# ---------------------------------------------------------------
def _table_exists(conn, name):
    row = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name=?",
        (name,)).fetchone()
    return row is not None


def _columns(conn, table):
    """Список имён колонок таблицы (пустой список, если таблицы нет)."""
    return [r["name"] for r in conn.execute(f"PRAGMA table_info({table})")]


def _rename_education_table(conn):
    """В старых версиях была опечатка в имени таблицы. Исправляем."""
    if _table_exists(conn, "educationProcces") and \
            not _table_exists(conn, "education_process"):
        conn.execute(
            "ALTER TABLE educationProcces RENAME TO education_process")
        conn.commit()


def _add_missing_columns(conn):
    """Добавляем новые колонки в существующие таблицы (без потери данных)."""
    cols = _columns(conn, "dct_student")
    if cols and "subgroup_id" not in cols:
        conn.execute(
            "ALTER TABLE dct_student "
            "ADD COLUMN subgroup_id INTEGER NOT NULL DEFAULT 0")

    cols = _columns(conn, "dct_disc")
    if cols and "gradeType" not in cols:
        conn.execute(
            "ALTER TABLE dct_disc "
            "ADD COLUMN gradeType TEXT NOT NULL DEFAULT 'numeric'")
    conn.commit()


def _fix_orphan_students(conn):
    """Студенты, ссылающиеся на удалённую подгруппу, переносятся в базовую."""
    rows = conn.execute(
        "SELECT s.id, s.group_id FROM dct_student s "
        "WHERE s.deleted=0 AND NOT EXISTS ("
        "  SELECT 1 FROM dct_group g "
        "  WHERE g.id=s.subgroup_id AND g.deleted=0)"
    ).fetchall()
    if not rows:
        return
    for r in rows:
        base = conn.execute(
            "SELECT id FROM dct_group WHERE group_id=? AND deleted=0 "
            "AND subgroupNumber=0 ORDER BY id LIMIT 1",
            (r["group_id"],)).fetchone()
        if base is None:
            # На всякий случай создаём базу
            cur = conn.execute(
                "INSERT INTO dct_group "
                "(update_date, deleted, group_id, subgroupNumber) "
                "VALUES (?, 0, ?, 0)", (now_str(), r["group_id"]))
            base_id = cur.lastrowid
        else:
            base_id = base["id"]
        conn.execute(
            "UPDATE dct_student SET subgroup_id=? WHERE id=?",
            (base_id, r["id"]))
    conn.commit()


def init_db():
    """Создаёт таблицы, если их ещё нет."""
    conn = get_connection()
    try:
        conn.executescript(SCHEMA)
        conn.commit()
    finally:
        conn.close()


# ---------------------------------------------------------------
#  Низкоуровневые хелперы
# ---------------------------------------------------------------
def execute(query, params=()):
    conn = get_connection()
    try:
        cur = conn.execute(query, params)
        conn.commit()
        return cur.lastrowid
    finally:
        conn.close()


def fetch(query, params=()):
    conn = get_connection()
    try:
        return [dict(r) for r in conn.execute(query, params).fetchall()]
    finally:
        conn.close()


def fetch_one(query, params=()):
    conn = get_connection()
    try:
        row = conn.execute(query, params).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()