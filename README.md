# SecureLab OS — University Lab Resource Manager

OS-policy simulator for a university computer lab (30 PCs, 100 students).
Implements MLFQ scheduling, Banker's deadlock avoidance, paging + RAM quota,
virtual filesystem with ACL, and a live Streamlit dashboard backed by SQLite.

## Quick start (dev mode)

    chmod +x run.sh
    ./run.sh
    # Browser: http://localhost:8501

## Run the tests

    python3 -m venv venv && source venv/bin/activate
    pip install -r requirements.txt
    pytest tests/ -v          # 10 passed

## Install as systemd service

    chmod +x deploy/install.sh deploy/uninstall.sh
    ./deploy/install.sh
    sudo systemctl status securelab

The service binds to 127.0.0.1 (the dashboard has no authentication).
For LAN access change `--server.address` in `deploy/securelab.service`.

## Demo scenarios (sidebar buttons)

1. 💥 Deadlock Demo — Banker's denies an unsafe request
2. 🔒 ACL Violation — student_002 blocked from student_001's file
3. ✅ ACL Grant — same access allowed after ACL entry
4. 🧠 Memory Quota — 400 MB request denied (256 MB quota = 64 pages)
5. ⚡ MLFQ Short Job — short job enters Q0 (highest priority)

When all 100 students finish, a new "wave" of students logs in so the
simulation (and the demos) never go idle.

## OS concept mapping

| Module | OS Concept | Real Ubuntu analogue |
|---|---|---|
| MLFQ | CPU scheduling | CFS/EEVDF in `kernel/sched/fair.c` |
| Banker's | Deadlock avoidance | Linux OOM-kills (no avoidance) |
| Paging | Memory management | `/proc/self/pagemap`, `mm/` |
| ACL | File security | `setfacl`/`getfacl` on ext4 |
| Audit | Forensics | `/var/log/audit/audit.log` |
| psutil | Monitoring | reads `/proc/*` |

## Design notes

- `LabEngine.lock` (RLock) guards the tick thread, scenario buttons and
  dashboard snapshots against race conditions.
- One engine per server process (`st.cache_resource`) — no thread per refresh.
- MLFQ priority boost also covers the currently running process.

## Known limitations (good viva answers)

- No authentication on the dashboard.
- Banker's algorithm is simulated with a small, fixed resource model.
- Virtual FS mirrors to `/tmp/securelab_fs`; it is a policy demo, not a real FS.

## Persistence

`securelab.db` — SQLite WAL mode. Survives restarts. Delete to reset history.
