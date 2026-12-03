"""数据库层：SQLite 连接管理与表结构定义。"""

import sqlite3

from flask import current_app, g

# 表结构集中在这里；新增表时在此追加 CREATE TABLE IF NOT EXISTS 语句
SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    username      TEXT    NOT NULL UNIQUE COLLATE NOCASE,
    email         TEXT    NOT NULL UNIQUE COLLATE NOCASE,
    password_hash TEXT    NOT NULL,
    created_at    TEXT    NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS foods (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id       INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    name          TEXT    NOT NULL,
    category      TEXT    NOT NULL,
    quantity      REAL    NOT NULL,
    unit          TEXT    NOT NULL,
    expires_on    TEXT    NOT NULL,  -- 到期日期，格式 YYYY-MM-DD
    notes         TEXT    NOT NULL DEFAULT '',
    created_at    TEXT    NOT NULL DEFAULT (datetime('now'))
);

-- 食材列表按到期日期排序，按 (用户, 到期日期) 建索引
CREATE INDEX IF NOT EXISTS idx_foods_user_expires_on ON foods (user_id, expires_on);
"""


def get_db():
    """获取当前请求上下文复用的数据库连接（请求结束时由 close_db 关闭）。"""
    if "db" not in g:
        g.db = sqlite3.connect(current_app.config["DATABASE_PATH"])
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


def close_db(_exc=None):
    """注册为 teardown 函数：每个请求结束后关闭连接。"""
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    """建表；表已存在时不会重复创建，也不会影响已有数据。"""
    get_db().executescript(SCHEMA)
