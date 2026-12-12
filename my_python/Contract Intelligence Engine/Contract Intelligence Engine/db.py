"""STEP 3 - MySQL access layer. ALL database work in the project goes through here."""
from contextlib import contextmanager
from mysql.connector import pooling
from config import MYSQL_CONFIG, POOL_SIZE

_pool = None


def _get_pool():
    global _pool
    if _pool is None:
        _pool = pooling.MySQLConnectionPool(
            pool_name="contract_pool",
            pool_size=POOL_SIZE,
            pool_reset_session=True,
            **MYSQL_CONFIG,
        )
    return _pool


@contextmanager
def get_conn():
    conn = _get_pool().get_connection()
    try:
        yield conn
    finally:
        conn.close()  # returns the connection to the pool


@contextmanager
def transaction():
    """Yields a cursor; commits on success, rolls back on any error."""
    conn = _get_pool().get_connection()
    cur = conn.cursor()
    try:
        yield cur
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        cur.close()
        conn.close()


def fetch_all(sql, params=None):
    with get_conn() as conn:
        cur = conn.cursor(dictionary=True)
        cur.execute(sql, params or ())
        rows = cur.fetchall()
        cur.close()
        return rows


def fetch_one(sql, params=None):
    rows = fetch_all(sql, params)
    return rows[0] if rows else None


def execute(sql, params=None):
    """INSERT / UPDATE / DELETE. Returns lastrowid."""
    with get_conn() as conn:
        cur = conn.cursor()
        cur.execute(sql, params or ())
        conn.commit()
        last_id = cur.lastrowid
        cur.close()
        return last_id


def ping():
    return fetch_one("SELECT 1 AS ok")["ok"] == 1
