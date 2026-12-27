import time, threading, random
from typing import List, Dict, Optional
from core.process import Process, ProcessState
from core.resources import ResourcePool, RESOURCE_NAMES
from core.scheduler import MLFQ
from core.banker import Banker
from core.memory import MemoryManager
from core.filesystem import VirtualFS
from core.persistence import Persistence

class LabEngine:
    """Simulation engine. All state mutation/reads go through self.lock
    (re-entrant) so the background tick thread, the scenario buttons and
    the dashboard snapshot never see half-updated state."""

    def __init__(self, n_students: int = 100,
                 db_path: Optional[str] = "securelab.db",
                 restore: bool = True):
        self.lock = threading.RLock()
        self.n_students = n_students
        self.persistence = Persistence(db_path) if db_path else None
        self._running = False
        self._thread: Optional[threading.Thread] = None
        self._init_state()
        if restore:
            self._restore_from_db()

    # ---------- state ----------
    def _init_state(self):
        with self.lock:
            self.pool = ResourcePool()
            self.scheduler = MLFQ()
            self.banker = Banker(self.pool, persistence=self.persistence)
            self.memory = MemoryManager()
            self.fs = VirtualFS(persistence=self.persistence)
            self.tick = 0
            self.procs: List[Process] = []
            self.finished: List[Process] = []
            self.event_log: List[Dict] = []
            self.wave = 0
            self._seed_students(self.n_students)

    def reset(self):
        """Fresh simulation (DB history is kept). Thread keeps running."""
        self._init_state()

    def _restore_from_db(self):
        if not self.persistence:
            return
        with self.lock:
            # DB returns newest-first; in-memory logs are oldest-first.
            self.event_log = self.persistence.load_recent_events(50)[::-1]
            self.banker.history = self.persistence.load_recent_banker(50)[::-1]
            self.fs.audit = self.persistence.load_recent_audit(100)[::-1]

    def _seed_students(self, n: int):
        rng = random.Random(42 + self.wave)
        for i in range(n):
            burst = rng.choice([3, 5, 8, 12, 20])
            max_need = [
                rng.randint(0, 1) if i % 5 == 0 else 0,
                rng.randint(0, 1) if i % 7 == 0 else 0,
                1,
                0,
            ]
            p = Process(pid=i, name=f"student_{i:03d}",
                        burst_time=burst, arrival_time=self.tick,
                        max_need=max_need)
            pages = rng.randint(2, 12)          # FIX: draw once
            ok, _ = self.memory.allocate(i, pages)
            p.memory_pages = pages if ok else 0
            self.fs.mkdir(f"/home/{p.name}", p.name)
            self.procs.append(p)
            self.scheduler.add(p)

    # ---------- simulation ----------
    def step(self):
        with self.lock:
            self.tick += 1
            ran = self.scheduler.tick()
            if self.tick % 5 == 0 and ran is not None \
                    and ran.state != ProcessState.TERMINATED:
                self._simulate_request(ran)
            for p in self.scheduler.all_waiting():
                p.waiting_time += 1
            if ran is not None and ran.state == ProcessState.TERMINATED:
                self.banker.release(ran)
                self.memory.free(ran.pid)
                ran.turnaround_time = self.tick - ran.arrival_time
                self.finished.append(ran)
                if self.persistence:
                    self.persistence.append_finished(ran)
                self._log("TERMINATED",
                          f"{ran.name} finished at tick {self.tick}")
            if self.scheduler.current is None and not self.scheduler.all_waiting():
                self._new_wave()

    def _new_wave(self):
        """All students done -> a new class logs in (keeps demos alive)."""
        self.wave += 1
        self.pool.available = self.pool.total[:]
        self.memory = MemoryManager()
        self.procs = []
        self._seed_students(self.n_students)
        self._log("NEW_WAVE", f"Wave {self.wave}: {self.n_students} new students logged in")

    def _simulate_request(self, proc: Process):
        rng = random.Random(hash((self.tick, proc.pid)) & 0xFFFF)
        if proc.need and sum(proc.need) > 0:
            req = [0] * len(RESOURCE_NAMES)
            for j in range(len(req)):
                if proc.need[j] > 0 and rng.random() < 0.5:
                    req[j] = 1
            if any(req):
                ok, reason = self.banker.request(self.procs, proc.pid, req, self.tick)
                self._log("GRANTED" if ok else "DEADLOCK_PREVENTED",
                          f"{proc.name} req {req} -> {reason}")

    def _log(self, kind: str, msg: str):
        with self.lock:
            entry = {"tick": self.tick, "kind": kind, "msg": msg}
            self.event_log.append(entry)
            if self.persistence:
                self.persistence.append_event(self.tick, kind, msg)
            if len(self.event_log) > 300:
                self.event_log = self.event_log[-300:]

    # ---------- background thread ----------
    def is_running(self) -> bool:
        return self._running and self._thread is not None and self._thread.is_alive()

    def start(self, interval: float = 0.1):
        if self.is_running():
            return
        self._running = True

        def loop():
            while self._running:
                self.step()
                time.sleep(interval)

        self._thread = threading.Thread(target=loop, daemon=True)
        self._thread.start()

    def stop(self):
        self._running = False
        if self._thread:
            self._thread.join(timeout=2)

    # ---------- dashboard view ----------
    def snapshot(self) -> Dict:
        with self.lock:
            running = self.scheduler.current
            return {
                "tick": self.tick,
                "queues": self.scheduler.queue_snapshot(),
                "running": running.name if running else None,
                "finished": len(self.finished),
                "total": len(self.procs),
                "resources": self.pool.snapshot(),
                "resource_usage_pct": self.pool.usage_percent(),
                "memory_used_mb": self.memory.total_used_mb(),
                "memory_total_mb": self.memory.total_mb(),
                "memory_per_student": dict(self.memory.usage_report()),
                "deadlocks_prevented": self.banker.deadlock_prevented_count(),
                "banker_last": self.banker.history[-1] if self.banker.history else None,
                "audit_recent": self.fs.recent_audit(15),
                "events_recent": self.event_log[-15:][::-1],
                "avg_waiting": round(
                    sum(p.waiting_time for p in self.procs) / max(1, len(self.procs)), 2),
            }
