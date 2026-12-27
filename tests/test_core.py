import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.process import Process
from core.banker import Banker
from core.resources import ResourcePool
from core.scheduler import MLFQ
from core.memory import MemoryManager
from core.filesystem import VirtualFS
from simulation.engine import LabEngine
from simulation.scenarios import Scenarios


def test_banker_safe_sequence():
    pool = ResourcePool(total=[10, 5, 7], available=[3, 3, 2])
    procs = [
        Process(pid=0, name="P0", burst_time=1, max_need=[2, 4, 2]),
        Process(pid=1, name="P1", burst_time=1, max_need=[3, 2, 2]),
    ]
    procs[0].allocation = [0, 1, 0]; procs[0].need = [2, 3, 2]
    procs[1].allocation = [2, 0, 0]; procs[1].need = [1, 2, 2]
    safe, order = Banker(pool).is_safe(
        [p.allocation for p in procs], [p.need for p in procs])
    assert safe and len(order) == 2


def test_banker_unsafe_request():
    pool = ResourcePool(total=[4, 2, 3], available=[2, 1, 1])
    p = Process(pid=0, name="P0", burst_time=1, max_need=[3, 2, 2])
    banker = Banker(pool)
    ok, reason = banker.request([p], 0, [2, 1, 1], tick=1)
    assert not ok
    assert "UNSAFE" in reason or "DENIED" in reason


def test_banker_safe_grant():
    pool = ResourcePool(total=[10, 5, 7], available=[3, 3, 2])
    p = Process(pid=0, name="P0", burst_time=1, max_need=[2, 2, 2])
    banker = Banker(pool)
    ok, reason = banker.request([p], 0, [1, 1, 1], tick=1)
    assert ok
    assert p.allocation == [1, 1, 1]
    assert p.need == [1, 1, 1]
    assert pool.available == [2, 2, 1]


def test_banker_exceeds_max_need():
    pool = ResourcePool(total=[4], available=[4])
    p = Process(pid=0, name="P0", burst_time=1, max_need=[1])
    ok, reason = Banker(pool).request([p], 0, [2], tick=1)
    assert not ok and "Exceeds" in reason


def test_mlfq_demotion():
    sched = MLFQ()
    p = Process(pid=1, name="hog", burst_time=20, max_need=[])
    sched.add(p)
    sched.tick()
    sched.tick()
    assert p.level == 1


def test_mlfq_boost_of_waiting_process():
    sched = MLFQ(boost_interval=3)
    p = Process(pid=2, name="victim", burst_time=50, max_need=[])
    sched.add(p)
    sched.tick(); sched.tick()      # quantum used up -> demoted to Q1
    assert p.level == 1
    sched.tick()                    # tick 3: boost fires -> back to Q0
    assert p.level == 0


def test_mlfq_boost_of_running_process():
    sched = MLFQ(boost_interval=4)
    p = Process(pid=3, name="runner", burst_time=50, max_need=[])
    sched.add(p)
    sched.tick(); sched.tick()      # demoted to Q1
    sched.tick()                    # now running inside Q1 quantum
    assert p.level == 1 and sched.current is p
    sched.tick()                    # tick 4: boost must reach the running proc
    assert p.level == 0


def test_memory_quota():
    mm = MemoryManager()           # quota = 64 pages
    ok, _ = mm.allocate(1, 60)
    assert ok
    ok, msg = mm.allocate(1, 10)
    assert not ok and "quota" in msg
    mm.free(1)
    assert len(mm.free_frames) == mm.total_frames


def test_acl(tmp_path):
    fs = VirtualFS(mirror_root=str(tmp_path))
    fs.mkdir("/home/a", "a")
    fs.create_file("/home/a/f.txt", "a", "hi")
    try:
        fs.open_file("b", "/home/a/f.txt", "r")
        assert False, "should be denied"
    except PermissionError:
        pass
    fs.set_acl("/home/a/f.txt", "b", {"r"})
    assert fs.open_file("b", "/home/a/f.txt", "r")
    assert fs.recent_audit(2)[1]["result"] == "DENIED"


def test_engine_runs_and_scenarios():
    eng = LabEngine(n_students=20, db_path=None)
    for _ in range(300):
        eng.step()
    snap = eng.snapshot()
    assert snap["tick"] == 300
    assert snap["finished"] > 0
    sc = Scenarios(eng)
    d = sc.deadlock_demo()
    assert d["granted"] is False and "UNSAFE" in d["reason"]
    assert sc.acl_violation_demo()["blocked"] is True
    assert "granted" in sc.acl_grant_demo()["result"]
    assert sc.memory_quota_demo()["granted"] is False
    assert sc.mlfq_demo()["student"].startswith("short_")
    eng.reset()
    assert eng.snapshot()["tick"] == 0
