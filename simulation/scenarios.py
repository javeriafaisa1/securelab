"""Demo scenarios — driven by dashboard buttons.
Every scenario holds engine.lock so the tick thread cannot interleave."""
from core.process import Process

class Scenarios:
    def __init__(self, engine):
        self.engine = engine

    def deadlock_demo(self):
        """Force an UNSAFE banker's state -> request denied."""
        eng = self.engine
        with eng.lock:
            # any three process objects will do; state is overwritten then restored
            active = eng.procs[:3]
            if len(active) < 3:
                return {"scenario": "deadlock", "error": "not enough active students"}

            saved_avail = eng.pool.available[:]
            saved = [(p.allocation[:], p.need[:]) for p in eng.procs]
            try:
                # PC total = 30
                #   A0 alloc=10 need=15 | A1 alloc=10 need=15 | A2 alloc=7 need=3
                #   available PC = 3. Granting A2's 3 PCs -> avail 0.
                #   A2 finishes -> releases 10 -> avail 10.
                #   A0 (needs 15) and A1 (needs 15) both stuck => UNSAFE.
                for p in eng.procs:
                    p.allocation = [0, 0, 0, 0]
                    p.need = [0, 0, 0, 0]
                eng.pool.available = [2, 2, 3, 100]
                active[0].allocation = [0, 0, 10, 0]
                active[0].need = [0, 0, 15, 0]
                active[1].allocation = [0, 0, 10, 0]
                active[1].need = [0, 0, 15, 0]
                active[2].allocation = [0, 0, 7, 0]
                active[2].need = [0, 0, 3, 0]

                ok, reason = eng.banker.request(
                    eng.procs, active[2].pid, [0, 0, 3, 0], eng.tick)
                eng._log("DEMO_DEADLOCK",
                         f"{active[2].name} req 3 PC -> {reason}")
            finally:
                eng.pool.available = saved_avail
                for i, p in enumerate(eng.procs):
                    p.allocation, p.need = saved[i]

            return {"scenario": "deadlock", "student": active[2].name,
                    "granted": ok, "reason": reason}

    def _ensure_secret(self, content):
        fs = self.engine.fs
        owner = "student_001"
        home = f"/home/{owner}"
        path = f"{home}/secret_exam.txt"
        if home not in fs.nodes:
            fs.mkdir(home, owner)
        if path not in fs.nodes:
            fs.create_file(path, owner, content)
        return owner, path

    def acl_violation_demo(self):
        eng = self.engine
        with eng.lock:
            _, path = self._ensure_secret("Q1: What is MLFQ? [CONFIDENTIAL]")
            intruder = "student_002"
            # make sure no leftover grant from the grant demo
            eng.fs.nodes[path].acl.pop(intruder, None)
            try:
                eng.fs.open_file(intruder, path, "r")
                return {"scenario": "acl", "result": "UNEXPECTED_SUCCESS"}
            except PermissionError as e:
                eng._log("DEMO_ACL", f"ACL violation blocked: {e}")
                return {"scenario": "acl", "result": str(e), "blocked": True}

    def acl_grant_demo(self):
        eng = self.engine
        with eng.lock:
            _, path = self._ensure_secret("shared now")
            reader = "student_002"
            eng.fs.set_acl(path, reader, {"r"})
            try:
                eng.fs.open_file(reader, path, "r")
                eng._log("DEMO_ACL", f"{reader} read {path} via ACL grant")
                return {"scenario": "acl_grant", "result": "access granted via ACL"}
            except PermissionError as e:
                return {"scenario": "acl_grant", "result": f"still blocked: {e}"}

    def memory_quota_demo(self):
        eng = self.engine
        with eng.lock:
            p = next((x for x in eng.procs
                      if x.state.value in ("READY", "RUNNING")), eng.procs[0])
            ok, msg = eng.memory.allocate(p.pid, 100)
            eng._log("DEMO_MEMORY", f"{p.name} requested 400 MB -> {msg}")
            return {"scenario": "memory", "student": p.name,
                    "granted": ok, "msg": msg}

    def mlfq_demo(self):
        eng = self.engine
        with eng.lock:
            new_pid = max(p.pid for p in eng.procs) + 1
            short = Process(pid=new_pid, name=f"short_{new_pid}",
                            burst_time=3, arrival_time=eng.tick,
                            max_need=[0, 0, 1, 0])
            eng.procs.append(short)
            eng.scheduler.add(short)
            eng._log("DEMO_MLFQ",
                     f"Added {short.name} (burst=3) -> Q0 (highest priority)")
            return {"scenario": "mlfq", "student": short.name}
