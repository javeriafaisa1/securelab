from collections import deque
from typing import List, Optional, Tuple
from .process import Process, ProcessState

class MLFQ:
    """
    Multi-Level Feedback Queue scheduler.
    Q0 (quantum=2) -> Q1 (4) -> Q2 (8) -> Q3 (16)
    - New process starts at Q0
    - Full quantum used -> demote
    - Voluntarily yielded -> stays same level (favours I/O-bound)
    - Priority boost every `boost_interval` ticks (anti-starvation);
      the boost also covers the currently running process.
    """
    def __init__(self, quanta: Tuple[int, ...] = (2, 4, 8, 16),
                 boost_interval: int = 50):
        self.queues: List[deque] = [deque() for _ in quanta]
        self.quanta = quanta
        self.boost_interval = boost_interval
        self.tick_count = 0
        self.current: Optional[Process] = None

    def add(self, proc: Process):
        proc.level = 0
        proc.quantum_left = self.quanta[0]
        proc.state = ProcessState.READY
        self.queues[0].append(proc)

    def boost_all(self):
        for q in self.queues[1:]:
            while q:
                p = q.popleft()
                p.level = 0
                p.quantum_left = self.quanta[0]
                self.queues[0].append(p)
        # FIX: the running process is in no queue, so boost it explicitly
        if self.current is not None:
            self.current.level = 0
            self.current.quantum_left = self.quanta[0]

    def tick(self) -> Optional[Process]:
        self.tick_count += 1
        if self.tick_count % self.boost_interval == 0:
            self.boost_all()
        if self.current is None:
            self.current = self._pick_next()
        if self.current is None:
            return None

        p = self.current
        p.state = ProcessState.RUNNING
        p.quantum_left -= 1
        p.cpu_time += 1
        p.remaining -= 1

        if p.remaining <= 0:
            p.state = ProcessState.TERMINATED
            self.current = None
            return p

        if p.quantum_left <= 0:
            self._requeue(p)
            self.current = None

        return p

    def _pick_next(self) -> Optional[Process]:
        for q in self.queues:
            if q:
                return q.popleft()
        return None

    def _requeue(self, p: Process):
        if p.yielded:
            p.yielded = False
            p.quantum_left = self.quanta[p.level]
        else:
            p.level = min(p.level + 1, len(self.queues) - 1)
            p.quantum_left = self.quanta[p.level]
        p.state = ProcessState.READY
        self.queues[p.level].append(p)

    def queue_snapshot(self) -> List[int]:
        return [len(q) for q in self.queues]

    def all_waiting(self) -> List[Process]:
        return [p for q in self.queues for p in q]
