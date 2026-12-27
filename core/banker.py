from typing import List, Tuple, Dict
from .process import Process

class Banker:
    def __init__(self, resource_pool, persistence=None):
        self.pool = resource_pool
        self.persistence = persistence
        self.history: List[Dict] = []

    def is_safe(self, allocation: List[List[int]],
                need: List[List[int]]) -> Tuple[bool, List[int]]:
        n = len(allocation)
        m = len(self.pool.available)
        work = self.pool.available[:]
        finish = [False] * n
        order: List[int] = []

        while True:
            progressed = False
            for i in range(n):
                if not finish[i] and all(need[i][j] <= work[j] for j in range(m)):
                    work = [work[j] + allocation[i][j] for j in range(m)]
                    finish[i] = True
                    order.append(i)
                    progressed = True
            if not progressed:
                break

        return all(finish), order

    def request(self, procs: List[Process], pid: int,
                request: List[int], tick: int) -> Tuple[bool, str]:
        m = len(self.pool.available)
        idx = next(i for i, x in enumerate(procs) if x.pid == pid)
        p = procs[idx]

        if any(request[j] > p.need[j] for j in range(m)):
            reason = "Exceeds declared max need"
            self._log(tick, pid, request, False, reason)
            return False, reason

        if any(request[j] > self.pool.available[j] for j in range(m)):
            reason = "Resource not available (wait)"
            self._log(tick, pid, request, False, reason)
            return False, reason

        # Trial allocation (FIX: index by list position, not by pid)
        alloc2 = [x.allocation[:] for x in procs]
        need2  = [x.need[:] for x in procs]
        avail2 = self.pool.available[:]
        for j in range(m):
            alloc2[idx][j] += request[j]
            need2[idx][j]  -= request[j]
            avail2[j]      -= request[j]

        saved = self.pool.available
        self.pool.available = avail2
        try:
            safe, order = self.is_safe(alloc2, need2)
        finally:
            self.pool.available = saved

        if safe:
            for j in range(m):
                p.allocation[j] += request[j]
                p.need[j]      -= request[j]
                self.pool.available[j] -= request[j]
            reason = f"Granted (safe order: {order})"
            self._log(tick, pid, request, True, reason)
            return True, reason

        reason = "UNSAFE — request DENIED (deadlock prevented)"
        self._log(tick, pid, request, False, reason)
        return False, reason

    def release(self, proc: Process):
        for j, amt in enumerate(proc.allocation):
            self.pool.available[j] += amt
            proc.allocation[j] = 0
        # a finished process needs nothing more
        proc.need = [0] * len(proc.need)

    def _log(self, tick, pid, request, granted, reason):
        entry = {"tick": tick, "pid": pid, "request": request[:],
                 "granted": granted, "reason": reason}
        self.history.append(entry)
        if len(self.history) > 500:
            self.history = self.history[-500:]
        if self.persistence:
            self.persistence.append_banker(entry)

    def deadlock_prevented_count(self) -> int:
        return sum(1 for h in self.history if "DENIED" in h["reason"])
