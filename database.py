"""Работа с базой данных SQLite: схема, низкоуровневые запросы."""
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
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    update_date       TEXT NOT NULL,
    deleted           INTEGER NOT NULL DEFAULT 0,
    student_id        INTEGER NOT NULL REFERENCES dct_student(id),
    work_id           INTEGER NOT NULL REFERENCES dct_work(id),
    grad              INTEGER CHECK(grad IS NULL OR (grad BETWEEN 0 AND 100)),
    has_achievement   INTEGER NOT NULL DEFAULT 0,
    dateGrad          TEXT,
    note              TEXT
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


def init_db():
    """Создаёт таблицы, если их ещё нет."""
    conn = get_connection()
    try:
        conn.executescript(SCHEMA)
        conn.commit()
    finally:
        conn.close()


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