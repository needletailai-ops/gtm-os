"""Database access. SUPABASE_DB_URL comes from the environment. `python db.py` creates any missing tables."""
import os, pathlib, threading, time
import psycopg
from psycopg.rows import dict_row


def _url():
    u = os.environ.get("SUPABASE_DB_URL")
    if not u: raise RuntimeError("SUPABASE_DB_URL not set")
    return u



# A small pool: connecting is slow, and one shared connection made every request wait for the one before it.
SIZE = int(os.environ.get("DB_POOL", "8"))
_slots = threading.BoundedSemaphore(SIZE)
_idle = []                  # (connection, when it was returned)
_idle_lock = threading.Lock()
_mine = threading.local()   # a nested conn() in one thread reuses its connection, so it sees its own writes and cannot deadlock itself

def _checkout():
    while True:
        with _idle_lock:
            item = _idle.pop() if _idle else None
        # No named prepared statements: they clash when a pooler shares one session between connections.
        if not item: return psycopg.connect(_url(), row_factory=dict_row, connect_timeout=10, prepare_threshold=None)
        c, since = item
        if c.closed or c.broken: continue
        if time.monotonic() - since > 30:   # ping only a connection that has sat idle
            try: c.execute("select 1"); c.rollback()
            except Exception:
                try: c.close()
                except Exception: pass
                continue
        return c

class _Borrow:
    def __enter__(self):
        if getattr(_mine, "depth", 0):
            _mine.depth += 1; return _mine.c
        _slots.acquire()
        try: _mine.c = _checkout()
        except BaseException:
            _slots.release(); raise
        _mine.depth = 1
        return _mine.c

    def __exit__(self, et, ev, tb):
        _mine.depth -= 1
        if _mine.depth: return False
        c, _mine.c = _mine.c, None
        ok = True
        try:
            (c.rollback if et else c.commit)()
        except Exception:
            ok = False
            if not et: raise   # a failed commit must not look like a save
        finally:
            if ok and not c.closed and not c.broken:
                with _idle_lock: _idle.append((c, time.monotonic()))
            else:
                try: c.close()
                except Exception: pass
            _slots.release()
        return False

def conn():
    return _Borrow()


if __name__ == "__main__":
    with conn() as c: c.execute((pathlib.Path(__file__).parent / "schema.sql").read_text(encoding="utf-8"))
    print("tables ready")
