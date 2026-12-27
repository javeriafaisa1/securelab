"""Real Ubuntu metrics via psutil (reads /proc) — proves it's not a toy."""
import os, platform, psutil

def host_info() -> dict:
    u = platform.uname()
    return {"system": u.system, "node": u.node, "release": u.release,
            "machine": u.machine, "python": platform.python_version()}

def host_snapshot() -> dict:
    vm = psutil.virtual_memory()
    cpu = psutil.cpu_percent(interval=0.0)
    try:
        l1, l5, l15 = os.getloadavg()
    except (OSError, AttributeError):
        l1 = l5 = l15 = 0.0
    du = psutil.disk_usage("/")
    return {
        "cpu_percent": cpu,
        "mem_percent": vm.percent,
        "mem_used_gb": round(vm.used / (1024**3), 2),
        "mem_total_gb": round(vm.total / (1024**3), 2),
        "load": (round(l1, 2), round(l5, 2), round(l15, 2)),
        "disk_percent": du.percent,
    }

def top_processes(n: int = 5) -> list:
    procs = []
    for p in psutil.process_iter(["pid", "name", "cpu_percent", "memory_percent"]):
        try:
            procs.append(p.info)
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            pass
    procs.sort(key=lambda x: (x.get("cpu_percent") or 0), reverse=True)
    return procs[:n]
