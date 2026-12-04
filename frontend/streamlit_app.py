from datetime import datetime
import os

import requests
import streamlit as st
import pandas as pd
from dotenv import load_dotenv

load_dotenv()

ADMIN_USERNAME = os.getenv("ADMIN_USERNAME", "admin")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "admin")
API_URL = "http://127.0.0.1:8000"

st.set_page_config(page_title="Ticket Resolver", page_icon="🎫", layout="wide")

PRIORITY_COLORS = {"High": "#dc2626", "Medium": "#d97706", "Low": "#16a34a"}


def pill(text, color):
    return (f'<span style="display:inline-block;padding:3px 12px;border-radius:999px;'
            f'font-size:0.8rem;font-weight:600;background:{color}1a;color:{color};'
            f'border:1px solid {color}55;">{text}</span>')


def time_left(due_iso):
    secs = (datetime.fromisoformat(due_iso) - datetime.now()).total_seconds()
    if secs < 0:
        return "OVERDUE"
    h, m = int(secs // 3600), int((secs % 3600) // 60)
    return f"{h}h {m}m"


def seconds_left(due_iso):
    return (datetime.fromisoformat(due_iso) - datetime.now()).total_seconds()


def sla_flag(due_iso):
    s = seconds_left(due_iso)
    return "🔴" if s < 0 else ("🟠" if s < 7200 else "🟢")


# ===== session state defaults =====
if "role" not in st.session_state:
    st.session_state.role = None
if "user_id" not in st.session_state:
    st.session_state.user_id = None
if "username" not in st.session_state:
    st.session_state.username = None


st.title("🎫 IT Support Ticket Resolver")


# ============================================================
#  NOT LOGGED IN — show login / register
# ============================================================
if st.session_state.role is None:
    st.caption("Please log in or register to continue.")
    login_tab, register_tab, admin_tab = st.tabs(["🔑 User login", "📝 Register", "🛠️ Admin login"])

    with login_tab:
        with st.form("user_login"):
            u = st.text_input("Username")
            p = st.text_input("Password", type="password")
            go = st.form_submit_button("Log in", type="primary")
        if go:
            try:
                r = requests.post(f"{API_URL}/login", json={"username": u, "password": p}, timeout=30)
                if r.status_code == 200:
                    data = r.json()
                    st.session_state.role = "user"
                    st.session_state.user_id = data["id"]
                    st.session_state.username = data["username"]
                    st.rerun()
                else:
                    st.error("Invalid username or password.")
            except requests.exceptions.ConnectionError:
                st.error("Could not reach the backend. Is uvicorn running?")

    with register_tab:
        with st.form("user_register"):
            nu = st.text_input("Choose a username")
            np_ = st.text_input("Choose a password", type="password")
            reg = st.form_submit_button("Register", type="primary")
        if reg:
            try:
                r = requests.post(f"{API_URL}/register", json={"username": nu, "password": np_}, timeout=30)
                if r.status_code == 200:
                    st.success("Account created! Switch to the User login tab to log in.")
                elif r.status_code == 400:
                    st.error("That username is already taken.")
                else:
                    st.error(f"Could not register: {r.status_code}")
            except requests.exceptions.ConnectionError:
                st.error("Could not reach the backend. Is uvicorn running?")

    with admin_tab:
        with st.form("admin_login"):
            au = st.text_input("Admin username")
            ap = st.text_input("Admin password", type="password")
            ago = st.form_submit_button("Log in as admin", type="primary")
        if ago:
            if au == ADMIN_USERNAME and ap == ADMIN_PASSWORD:
                st.session_state.role = "admin"
                st.session_state.username = au
                st.rerun()
            else:
                st.error("Incorrect admin credentials.")

    st.stop()


# ============================================================
#  LOGGED IN — top bar with logout
# ============================================================
top = st.columns([4, 1])
top[0].caption(f"Logged in as **{st.session_state.username}** ({st.session_state.role})")
if top[1].button("Log out"):
    st.session_state.role = None
    st.session_state.user_id = None
    st.session_state.username = None
    st.rerun()


# ============================================================
#  REGULAR USER VIEW
# ============================================================
if st.session_state.role == "user":
    raise_tab, mine_tab = st.tabs(["📝 Raise a ticket", "📜 My tickets"])

    with raise_tab:
        with st.form("ticket_form"):
            subject = st.text_input("Subject", placeholder="e.g. Cannot connect to VPN")
            body = st.text_area("Description", placeholder="Describe the issue...")
            submitted = st.form_submit_button("Submit ticket", type="primary")
        if submitted:
            if not subject.strip() or not body.strip():
                st.warning("Please fill in both fields.")
            else:
                try:
                    resp = requests.post(
                        f"{API_URL}/classify",
                        json={"subject": subject, "body": body, "user_id": st.session_state.user_id},
                        timeout=30,
                    )
                    if resp.status_code == 200:
                        r = resp.json()
                        st.success(f"✅ Ticket #{r['ticket_id']} submitted!")
                        st.caption(f"Category: {r['category']} · Priority: {r['priority']}")
                        deadline = r["sla_due_at"].replace("T", " ")
                        st.write(f"📅 **Expected response by:** {deadline}")
                        st.info("Your ticket is now with the support team. Check 'My tickets' for the resolution.")
                    else:
                        st.error(f"Error: {resp.status_code}")
                except requests.exceptions.ConnectionError:
                    st.error("Could not reach the backend. Is uvicorn running?")

    with mine_tab:
        st.caption("Your tickets and their resolutions.")
        if st.button("🔄 Refresh"):
            st.rerun()
        try:
            resp = requests.get(f"{API_URL}/my-tickets", params={"user_id": st.session_state.user_id}, timeout=30)
            if resp.status_code == 200:
                tickets = resp.json()
                if not tickets:
                    st.info("You haven't raised any tickets yet.")
                else:
                    for t in tickets:
                        with st.container(border=True):
                            st.markdown(f"**#{t['id']} — {t['subject']}**")
                            st.caption(f"Status: {t['status']} · Category: {t.get('category','-')} · Priority: {t.get('priority','-')}")
                            if t.get("sla_due_at"):
                                deadline = str(t["sla_due_at"]).replace("T", " ")[:16]
                                st.caption(f"📅 Expected response by: {deadline}")
                            st.write(t["body"])
                            if t["status"] == "Resolved" and t.get("resolution"):
                                st.success("**Resolution:**")
                                st.markdown(t["resolution"])
                            else:
                                st.info("⏳ Awaiting resolution from the support team.")
            else:
                st.error(f"Could not load your tickets: {resp.status_code}")
        except requests.exceptions.ConnectionError:
            st.error("Could not reach the backend. Is uvicorn running?")


# ============================================================
#  ADMIN VIEW
# ============================================================
elif st.session_state.role == "admin":
    dash_tab, all_tab, users_tab = st.tabs(["📊 Dashboard", "📜 All tickets", "👥 Users"])

    with dash_tab:
        if st.button("🔄 Refresh dashboard"):
            st.rerun()
        try:
            stats = requests.get(f"{API_URL}/stats", timeout=30).json()
            queue = requests.get(f"{API_URL}/queue", timeout=30).json()

            overdue = [t for t in queue if seconds_left(t["sla_due_at"]) < 0]
            soon = [t for t in queue if 0 <= seconds_left(t["sla_due_at"]) < 7200]
            if overdue or soon:
                parts = []
                if overdue:
                    parts.append(f"🔴 **{len(overdue)} OVERDUE**")
                if soon:
                    parts.append(f"🟠 **{len(soon)} breaching within 2h**")
                st.error(" | ".join(parts) + " — needs attention!")

            by_status = stats["by_status"]
            m1, m2, m3, m4, m5 = st.columns(5)
            m1.metric("Total", stats["total"])
            m2.metric("To Do", by_status.get("To Do", 0))
            m3.metric("In Progress", by_status.get("In Progress", 0))
            m4.metric("Resolved", by_status.get("Resolved", 0))
            m5.metric("⚠️ Overdue", stats["overdue"])

            st.divider()
            st.markdown("#### SLA breach queue (most urgent first)")
            if not queue:
                st.success("No open tickets. All caught up! 🎉")
            else:
                rows = [{
                    "Flag": sla_flag(t["sla_due_at"]), "ID": t["id"], "Subject": t["subject"],
                    "Category": t["category"], "Priority": t["priority"],
                    "Status": t["status"], "Time left": time_left(t["sla_due_at"]),
                } for t in queue]
                st.markdown(pd.DataFrame(rows).to_markdown(index=False))

            st.divider()
            st.markdown("#### Update ticket status")
            u1, u2, u3 = st.columns([1, 2, 1])
            tid = u1.number_input("Ticket ID", min_value=1, step=1, key="status_id")
            ns = u2.selectbox("New status", ["To Do", "In Progress", "Resolved"])
            if u3.button("Update", type="primary"):
                rr = requests.patch(f"{API_URL}/tickets/{int(tid)}/status", json={"status": ns}, timeout=30)
                if rr.status_code == 200:
                    st.success(f"Ticket #{int(tid)} set to '{ns}'.")
                    st.rerun()
                else:
                    st.error(f"Failed: {rr.text}")

            st.divider()
            st.markdown("#### ✍️ Resolve a ticket")
            rid = st.number_input("Ticket ID to resolve", min_value=1, step=1, key="resolve_id")
            if st.button("Load ticket & suggest fix"):
                tks = requests.get(f"{API_URL}/tickets", timeout=30).json()
                match = next((x for x in tks if x["id"] == int(rid)), None)
                if not match:
                    st.error("No ticket with that ID.")
                else:
                    st.session_state.resolve_subject = match["subject"]
                    with st.spinner("Getting AI suggestion..."):
                        sr = requests.post(f"{API_URL}/suggest",
                            json={"subject": match["subject"], "body": match.get("body") or match["subject"]},
                            timeout=120)
                        st.session_state.resolve_draft = sr.json().get("draft", "") if sr.status_code == 200 else ""
            if "resolve_draft" in st.session_state:
                st.write(f"**Resolving:** {st.session_state.get('resolve_subject','')}")
                ft = st.text_area("Final resolution", value=st.session_state.resolve_draft, height=200)
                if st.button("✅ Send resolution & mark Resolved", type="primary"):
                    rr = requests.patch(f"{API_URL}/tickets/{int(rid)}/resolve", json={"resolution": ft}, timeout=30)
                    if rr.status_code == 200:
                        st.success(f"Ticket #{int(rid)} resolved. The user can now see it.")
                        del st.session_state["resolve_draft"]
                        st.rerun()
                    else:
                        st.error(f"Failed: {rr.text}")
        except requests.exceptions.ConnectionError:
            st.error("Could not reach the backend. Is uvicorn running?")

    with all_tab:
        st.caption("Every ticket from all users.")
        if st.button("🔄 Refresh tickets"):
            st.rerun()
        try:
            resp = requests.get(f"{API_URL}/tickets", timeout=30)
            if resp.status_code == 200:
                tickets = resp.json()
                if not tickets:
                    st.info("No tickets yet.")
                else:
                    df = pd.DataFrame(tickets)[["id", "subject", "category", "priority", "status", "created_at"]]
                    st.markdown(df.to_markdown(index=False))
                    st.caption(f"{len(tickets)} ticket(s) total.")
                    st.divider()
                    st.markdown("**📄 Download a ticket as PDF**")
                    d1, d2 = st.columns([1, 3])
                    pid = d1.number_input("Ticket ID", min_value=1, step=1, key="pdf_id")
                    if d2.button("Generate PDF"):
                        pr = requests.get(f"{API_URL}/tickets/{int(pid)}/pdf", timeout=30)
                        if pr.status_code == 200:
                            st.download_button("⬇️ Download PDF", data=pr.content,
                                file_name=f"ticket_{int(pid)}.pdf", mime="application/pdf")
                        else:
                            st.error("No ticket with that ID.")
        except requests.exceptions.ConnectionError:
            st.error("Could not reach the backend. Is uvicorn running?")

    with users_tab:
        st.caption("All registered users.")
        if st.button("🔄 Refresh users"):
            st.rerun()
        try:
            resp = requests.get(f"{API_URL}/users", timeout=30)
            if resp.status_code == 200:
                users = resp.json()
                if not users:
                    st.info("No users registered yet.")
                else:
                    df = pd.DataFrame(users)[["id", "username", "created_at"]]
                    st.markdown(df.to_markdown(index=False))
                    st.caption(f"{len(users)} user(s) registered.")
        except requests.exceptions.ConnectionError:
            st.error("Could not reach the backend. Is uvicorn running?")