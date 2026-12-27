import sys, os, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import streamlit as st
import plotly.graph_objects as go
from simulation.engine import LabEngine
from simulation.scenarios import Scenarios
from linux_integration.host_monitor import host_snapshot, host_info, top_processes

st.set_page_config(page_title="SecureLab OS", layout="wide", page_icon="🖥️")
st.title("🖥️ SecureLab OS — University Lab Resource Manager")


# One engine per server process (NOT per browser session) -> no thread leak.
@st.cache_resource
def get_engine() -> LabEngine:
    e = LabEngine(n_students=100, db_path="securelab.db")
    e.start(interval=0.15)
    return e


if "last_scenario" not in st.session_state:
    st.session_state.last_scenario = None

eng: LabEngine = get_engine()
scen = Scenarios(eng)

# ============================ SIDEBAR ============================
with st.sidebar:
    st.header("⚙️ Controls")
    c1, c2 = st.columns(2)
    with c1:
        if st.button("⏸ Pause"):
            eng.stop()
    with c2:
        if st.button("▶ Resume"):
            eng.start(interval=0.15)
    st.caption("Status: " + ("▶ running" if eng.is_running() else "⏸ paused"))

    if st.button("🔄 Reset Simulation"):
        eng.reset()
        st.session_state.last_scenario = None
        st.rerun()

    auto = st.checkbox("Auto-refresh (1 s)", value=True, key="auto_refresh")

    st.divider()
    st.header("🎬 Demo Scenarios")
    if st.button("💥 Deadlock Demo (Banker's)"):
        st.session_state.last_scenario = scen.deadlock_demo()
    if st.button("🔒 ACL Violation (denied)"):
        st.session_state.last_scenario = scen.acl_violation_demo()
    if st.button("✅ ACL Grant (allowed)"):
        st.session_state.last_scenario = scen.acl_grant_demo()
    if st.button("🧠 Memory Quota Exceeded"):
        st.session_state.last_scenario = scen.memory_quota_demo()
    if st.button("⚡ MLFQ Short Job"):
        st.session_state.last_scenario = scen.mlfq_demo()

    st.divider()
    st.header("💾 Persistence")
    if eng.persistence:
        st.caption(f"DB: `{eng.persistence.db_path}`")
        for k, v in eng.persistence.stats().items():
            st.write(f"**{k}**: {v} rows")
    else:
        st.caption("Persistence disabled")

# ============================ LAST SCENARIO ============================
if st.session_state.last_scenario:
    with st.container(border=True):
        st.markdown("**🎬 Last scenario result**")
        st.json(st.session_state.last_scenario)

# ============================ SNAPSHOT ============================
snap = eng.snapshot()

k1, k2, k3, k4, k5 = st.columns(5)
k1.metric("Tick", snap["tick"])
k2.metric("Running", snap["running"] or "—")
k3.metric("Finished (session)", f"{snap['finished']}")
k4.metric("Deadlocks Prevented", snap["deadlocks_prevented"])
k5.metric("Avg Waiting Time", snap["avg_waiting"])

hi = host_info()
st.caption(f"Host: **{hi['system']} {hi['release']}** | Python {hi['python']}")

# ============================ TABS ============================
tab_live, tab_hist = st.tabs(["🎬 Live Simulation", "📚 Persistent History (SQLite)"])

with tab_live:
    st.subheader("📊 MLFQ Queues (Q0 = highest priority)")
    qc = st.columns(4)
    for i, (col, cnt) in enumerate(zip(qc, snap["queues"])):
        col.metric(f"Q{i} (q={eng.scheduler.quanta[i]})", cnt)

    st.subheader("🔧 Shared Resource Usage")
    fig = go.Figure(data=[go.Bar(
        x=list(snap["resource_usage_pct"].keys()),
        y=list(snap["resource_usage_pct"].values()),
        text=[f"{v}%" for v in snap["resource_usage_pct"].values()],
        textposition="auto", marker_color="#4C78A8")])
    fig.update_layout(yaxis_range=[0, 100], height=300, margin=dict(t=10, b=10))
    st.plotly_chart(fig)

    st.subheader("🧠 Memory Usage (MB per student)")
    mem = snap["memory_per_student"]
    if mem:
        top = sorted(mem.items(), key=lambda kv: kv[1], reverse=True)[:15]
        fig2 = go.Figure(data=[go.Bar(
            x=[f"student_{p:03d}" for p, _ in top],
            y=[m for _, m in top],
            text=[f"{m} MB" for _, m in top],
            textposition="auto", marker_color="#F58518")])
        fig2.update_layout(yaxis_title="MB", height=300, margin=dict(t=10, b=10))
        st.plotly_chart(fig2)
        st.caption(f"Total RAM: **{snap['memory_used_mb']} MB / {snap['memory_total_mb']} MB** "
                   f"| quota = 256 MB/student")

    st.subheader("🛡️ Banker's Algorithm — Last Decision")
    bl = snap["banker_last"]
    if bl:
        colour = "🟢" if bl["granted"] else "🔴"
        st.markdown(f"{colour} **Tick {bl['tick']}** — `student_{bl['pid']:03d}` "
                    f"requested `{bl['request']}` → **{bl['reason']}**")
    else:
        st.info("No resource requests yet.")

    left, right = st.columns(2)
    with left:
        st.subheader("📜 Recent FS Audit")
        if snap["audit_recent"]:
            st.dataframe(snap["audit_recent"], height=200)
        else:
            st.info("No file accesses yet.")
    with right:
        st.subheader("🗒️ Recent Events")
        if snap["events_recent"]:
            st.dataframe(snap["events_recent"], height=200)
        else:
            st.info("No events yet.")

    st.divider()
    st.subheader("🖧 Real Host Metrics (psutil → /proc)")
    hs = host_snapshot()
    h1, h2, h3, h4 = st.columns(4)
    h1.metric("CPU %", hs["cpu_percent"])
    h2.metric("RAM %", hs["mem_percent"])
    h3.metric("Disk %", hs["disk_percent"])
    h4.metric("Load", str(hs["load"]))
    with st.expander("Top 5 host processes"):
        st.dataframe(top_processes(5))

with tab_hist:
    st.subheader("📚 Persistent Audit Trail (survives restart)")
    if eng.persistence:
        stats = eng.persistence.stats()
        sc = st.columns(4)
        sc[0].metric("Audit rows", stats["audit"])
        sc[1].metric("Banker decisions", stats["banker_history"])
        sc[2].metric("Events", stats["events"])
        sc[3].metric("Finished procs", stats["finished"])

        st.markdown("### Recent filesystem audit (all sessions)")
        ha = eng.persistence.load_recent_audit(30)
        if ha:
            st.dataframe(ha, height=250)
        else:
            st.info("Empty — run scenarios to populate.")

        st.markdown("### Recent Banker decisions (all sessions)")
        hb = eng.persistence.load_recent_banker(20)
        if hb:
            for h in hb:
                colour = "🟢" if h["granted"] else "🔴"
                st.markdown(f"{colour} **Tick {h['tick']}** `student_{h['pid']:03d}` "
                            f"req={h['request']} → {h['reason']}")
        else:
            st.info("Empty — run scenarios to populate.")
    else:
        st.info("Persistence disabled")

# ---- auto-refresh ----
if auto:
    time.sleep(1)
    st.rerun()
