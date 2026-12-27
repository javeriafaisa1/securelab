"""Thread-safe SQLite logger (WAL mode) — audit trail survives restarts."""
import sqlite3, threading, json
from typing import List, Dict

class Persistence:
    def __init__(self, db_path: str = "securelab.db"):
        self.db_path = db_path
        self._lock = threading.Lock()
        self._conn = sqlite3.connect(db_path, check_same_thread=False)
        if db_path != ":memory:":
            try:
                self._conn.execute("PRAGMA journal_mode=WAL")
                self._conn.execute("PRAGMA synchronous=NORMAL")
            except sqlite3.OperationalError:
                pass
        self._init_schema()

    def _init_schema(self):
        with self._lock:
            self._conn.executescript("""
                CREATE TABLE IF NOT EXISTS audit (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    ts TEXT NOT NULL, user TEXT NOT NULL,
                    path TEXT NOT NULL, action TEXT NOT NULL,
                    result TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_audit_ts ON audit(ts);

                CREATE TABLE IF NOT EXISTS banker_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    tick INTEGER NOT NULL, pid INTEGER NOT NULL,
                    request TEXT NOT NULL, granted INTEGER NOT NULL,
                    reason TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    tick INTEGER NOT NULL, kind TEXT NOT NULL, msg TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS finished (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    pid INTEGER NOT NULL, name TEXT NOT NULL,
                    burst INTEGER, cpu_time INTEGER,
                    waiting INTEGER, turnaround INTEGER
                );
            """)
            self._conn.commit()

    def append_audit(self, entry: Dict):
        with self._lock:
            try:
                self._conn.execute(
                    "INSERT INTO audit(ts,user,path,action,result) VALUES(?,?,?,?,?)",
                    (entry["ts"], entry["user"], entry["path"],
                     entry["action"], entry["result"]),
                )
                self._conn.commit()
            except Exception:
                pass

    def append_banker(self, entry: Dict):
        with self._lock:
            try:
                self._conn.execute(
                    "INSERT INTO banker_history(tick,pid,request,granted,reason) VALUES(?,?,?,?,?)",
                    (entry["tick"], entry["pid"], json.dumps(entry["request"]),
                     int(entry["granted"]), entry["reason"]),
                )
                self._conn.commit()
            except Exception:
                pass

    def append_event(self, tick: int, kind: str, msg: str):
        with self._lock:
            try:
                self._conn.execute(
                    "INSERT INTO events(tick,kind,msg) VALUES(?,?,?)",
                    (tick, kind, msg),
                )
                self._conn.commit()
            except Exception:
                pass

    def append_finished(self, proc):
        with self._lock:
            try:
                self._conn.execute(
                    "INSERT INTO finished(pid,name,burst,cpu_time,waiting,turnaround) VALUES(?,?,?,?,?,?)",
                    (proc.pid, proc.name, proc.burst_time, proc.cpu_time,
                     proc.waiting_time, proc.turnaround_time),
                )
                self._conn.commit()
            except Exception:
                pass

    # NOTE: load_recent_* return NEWEST FIRST.
    def load_recent_audit(self, n: int = 50) -> List[Dict]:
        with self._lock:
            cur = self._conn.execute(
                "SELECT ts,user,path,action,result FROM audit ORDER BY id DESC LIMIT ?", (n,))
            return [{"ts": r[0], "user": r[1], "path": r[2],
                     "action": r[3], "result": r[4]} for r in cur]

    def load_recent_banker(self, n: int = 50) -> List[Dict]:
        with self._lock:
            cur = self._conn.execute(
                "SELECT tick,pid,request,granted,reason FROM banker_history ORDER BY id DESC LIMIT ?", (n,))
            return [{"tick": r[0], "pid": r[1], "request": json.loads(r[2]),
                     "granted": bool(r[3]), "reason": r[4]} for r in cur]

    def load_recent_events(self, n: int = 50) -> List[Dict]:
        with self._lock:
            cur = self._conn.execute(
                "SELECT tick,kind,msg FROM events ORDER BY id DESC LIMIT ?", (n,))
            return [{"tick": r[0], "kind": r[1], "msg": r[2]} for r in cur]

    def stats(self) -> Dict[str, int]:
        with self._lock:
            out = {}
            for tbl in ("audit", "banker_history", "events", "finished"):
                cur = self._conn.execute(f"SELECT COUNT(*) FROM {tbl}")
                out[tbl] = cur.fetchone()[0]
            return out

    def close(self):
        with self._lock:
            try:
                self._conn.close()
            except Exception:
                pass
