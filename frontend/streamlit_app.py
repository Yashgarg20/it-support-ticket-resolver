"""
streamlit_app.py
----------------
IT Support Ticket Resolver — enhanced UI.

Three tabs:
  - Classify: submit a ticket (categorize, triage, save) + summary + AI resolution.
  - History:  all saved tickets + PDF export.
  - Admin:    dashboard — SLA alert banner, status counts, analytics charts,
              SLA countdown, breach queue, status updates, and resolve-a-ticket
              (password-protected).

Run with:  streamlit run frontend/streamlit_app.py
"""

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

st.set_page_config(
    page_title="Ticket Resolver",
    page_icon="🎫",
    layout="wide",
    initial_sidebar_state="expanded",
)


# ============================================================
#  STYLING
# ============================================================
def inject_css():
    st.markdown(
        """
        <style>
        .block-container { padding-top: 2rem; }
        .stButton > button {
            border-radius: 8px;
            font-weight: 600;
            padding: 0.4rem 1rem;
        }
        .app-banner {
            background: linear-gradient(135deg, #4f46e5 0%, #7c3aed 100%);
            padding: 1.4rem 1.8rem;
            border-radius: 14px;
            color: white;
            margin-bottom: 1.5rem;
            box-shadow: 0 4px 14px rgba(79,70,229,0.25);
        }
        .app-banner h1 { margin: 0; font-size: 1.8rem; color: white; }
        .app-banner p  { margin: 0.3rem 0 0; opacity: 0.9; font-size: 0.95rem; }
        .pill {
            display: inline-block;
            padding: 3px 12px;
            border-radius: 999px;
            font-size: 0.8rem;
            font-weight: 600;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def pill(text: str, color: str) -> str:
    return (
        f'<span class="pill" '
        f'style="background:{color}1a;color:{color};border:1px solid {color}55;">'
        f"{text}</span>"
    )


PRIORITY_COLORS = {"High": "#dc2626", "Medium": "#d97706", "Low": "#16a34a"}
STATUS_COLORS = {
    "To Do": "#6b7280",
    "In Progress": "#2563eb",
    "Resolved": "#16a34a",
}


inject_css()

# ---- Header banner ----
st.markdown(
    """
    <div class="app-banner">
        <h1>🎫 IT Support Ticket Resolver</h1>
        <p>AI-assisted triage &amp; resolution — classify, prioritise, and resolve tickets</p>
    </div>
    """,
    unsafe_allow_html=True,
)

# ---- Sidebar ----
with st.sidebar:
    st.header("About")
    st.write(
        "An AI-assisted support tool that classifies tickets, predicts SLA "
        "breaches, and suggests resolutions from past tickets using RAG."
    )
    st.divider()
    st.caption("**Priority levels**")
    st.markdown(pill("High", "#dc2626"), unsafe_allow_html=True)
    st.markdown(pill("Medium", "#d97706"), unsafe_allow_html=True)
    st.markdown(pill("Low", "#16a34a"), unsafe_allow_html=True)
    st.divider()
    st.caption("Built for the Yash Technologies internship project.")


# ============================================================
#  HELPERS
# ============================================================
def time_left(due_iso: str) -> str:
    secs = (datetime.fromisoformat(due_iso) - datetime.now()).total_seconds()
    if secs < 0:
        return "OVERDUE"
    hours, minutes = int(secs // 3600), int((secs % 3600) // 60)
    return f"{hours}h {minutes}m"


def seconds_left(due_iso: str) -> float:
    return (datetime.fromisoformat(due_iso) - datetime.now()).total_seconds()


def sla_flag(due_iso: str) -> str:
    secs = seconds_left(due_iso)
    if secs < 0:
        return "🔴"
    if secs < 7200:
        return "🟠"
    return "🟢"


tab_classify, tab_history, tab_admin = st.tabs(
    ["📝 Classify a ticket", "📜 History", "📊 Admin dashboard"]
)


# ============================================================
#  CLASSIFY TAB
# ============================================================
with tab_classify:
    st.caption("Type a support ticket; it will be categorised, triaged and saved.")

    with st.form("ticket_form"):
        subject = st.text_input("Subject", placeholder="e.g. Cannot connect to VPN")
        body = st.text_area("Description", placeholder="Describe the issue...")
        submitted = st.form_submit_button("Classify ticket", type="primary")

    if submitted:
        if not subject.strip() or not body.strip():
            st.warning("Please fill in both fields.")
        else:
            try:
                resp = requests.post(
                    f"{API_URL}/classify",
                    json={"subject": subject, "body": body},
                    timeout=10,
                )
                if resp.status_code == 200:
                    r = resp.json()
                    with st.container(border=True):
                        st.markdown("#### Result")
                        c1, c2, c3 = st.columns(3)
                        c1.metric("Category", r["category"].title())
                        c2.markdown("**Priority**")
                        c2.markdown(
                            pill(r["priority"], PRIORITY_COLORS.get(r["priority"], "#6b7280")),
                            unsafe_allow_html=True,
                        )
                        c3.metric("Confidence", f"{r['confidence']:.0%}")
                        st.progress(r["confidence"])
                        st.caption(
                            f"⏱ SLA deadline: {r['sla_due_at'].replace('T', ' ')} "
                            f"· {r['sla_hours_allowed']} hours allowed"
                        )
                        if r["confidence"] < 0.60:
                            st.info(
                                "Low confidence — this ticket would be flagged "
                                "for a human agent to review."
                            )
                        st.caption(f"✅ Saved as ticket #{r['ticket_id']}.")

                    st.session_state.last_ticket = {"subject": subject, "body": body}
                else:
                    st.error(f"API error {resp.status_code}: {resp.text}")
            except requests.exceptions.ConnectionError:
                st.error("Could not reach the backend. Is uvicorn running?")

    # --- AI tools for the last classified ticket ---
    if "last_ticket" in st.session_state:
        st.divider()

        # Thread summarization
        st.markdown("### 📝 One-line summary")
        st.caption("Condenses the ticket into a single scannable line.")
        if st.button("Summarize ticket"):
            with st.spinner("Summarizing..."):
                try:
                    sm = requests.post(
                        f"{API_URL}/summarize",
                        json=st.session_state.last_ticket,
                        timeout=60,
                    )
                    if sm.status_code == 200:
                        st.success(sm.json()["summary"])
                    else:
                        st.error(f"Summarize failed: {sm.status_code}")
                except requests.exceptions.ConnectionError:
                    st.error("Could not reach the backend. Is uvicorn running?")

        st.divider()

        # AI resolution suggester
        st.markdown("### 🤖 AI suggested resolution")
        st.caption("Uses RAG: finds similar past tickets, then drafts a cited fix.")

        if st.button("Suggest resolution", type="primary"):
            with st.spinner("Generating resolution locally... (a few seconds)"):
                try:
                    resp = requests.post(
                        f"{API_URL}/suggest",
                        json=st.session_state.last_ticket,
                        timeout=120,
                    )
                    if resp.status_code == 200:
                        data = resp.json()
                        with st.container(border=True):
                            st.markdown(data["draft"])
                        with st.expander("📄 Sources it used"):
                            for s in data["sources"]:
                                st.markdown(
                                    f"**[{s['similarity']}] {s['subject']}**  \n"
                                    f"{s['resolution']}"
                                )
                    else:
                        st.error(f"Suggest failed: {resp.status_code} {resp.text}")
                except requests.exceptions.ConnectionError:
                    st.error("Could not reach the backend. Is uvicorn running?")
                except requests.exceptions.Timeout:
                    st.error("Generation timed out. The model may be loading; try again.")


# ============================================================
#  HISTORY TAB
# ============================================================
with tab_history:
    st.caption("All saved tickets, newest first.")
    if st.button("🔄 Refresh history"):
        st.rerun()
    try:
        resp = requests.get(f"{API_URL}/tickets", timeout=30)
        if resp.status_code == 200:
            tickets = resp.json()
            if not tickets:
                st.info("No tickets saved yet.")
            else:
                df = pd.DataFrame(tickets)[
                    ["id", "subject", "category", "priority", "status", "created_at"]
                ]
                st.dataframe(
                    df,
                    use_container_width=True,
                    hide_index=True,
                    column_config={
                        "id": st.column_config.NumberColumn("ID", width="small"),
                        "subject": st.column_config.TextColumn("Subject", width="large"),
                        "category": "Category",
                        "priority": "Priority",
                        "status": "Status",
                        "created_at": st.column_config.DatetimeColumn(
                            "Created", format="DD MMM YYYY, HH:mm"
                        ),
                    },
                )
                st.caption(f"{len(tickets)} ticket(s) total.")

                # --- PDF download ---
                st.divider()
                st.markdown("**📄 Download a ticket as PDF**")
                dcol1, dcol2 = st.columns([1, 3])
                pdf_id = dcol1.number_input(
                    "Ticket ID", min_value=1, step=1, key="pdf_id"
                )
                if dcol2.button("Generate PDF"):
                    try:
                        pr = requests.get(
                            f"{API_URL}/tickets/{int(pdf_id)}/pdf", timeout=15
                        )
                        if pr.status_code == 200:
                            st.download_button(
                                "⬇️ Download PDF",
                                data=pr.content,
                                file_name=f"ticket_{int(pdf_id)}.pdf",
                                mime="application/pdf",
                            )
                        elif pr.status_code == 404:
                            st.error("No ticket with that ID.")
                        else:
                            st.error(f"Could not generate PDF: {pr.status_code}")
                    except requests.exceptions.ConnectionError:
                        st.error("Could not reach the backend. Is uvicorn running?")
        else:
            st.error(f"Could not load tickets: {resp.status_code}")
    except requests.exceptions.ConnectionError:
        st.error("Could not reach the backend. Is uvicorn running?")


# ============================================================
#  ADMIN TAB
# ============================================================
with tab_admin:
    if "admin_logged_in" not in st.session_state:
        st.session_state.admin_logged_in = False

    if not st.session_state.admin_logged_in:
        st.markdown("#### 🔒 Admin login")
        with st.form("login_form"):
            username = st.text_input("Username")
            password = st.text_input("Password", type="password")
            login = st.form_submit_button("Log in", type="primary")
        if login:
            if username == ADMIN_USERNAME and password == ADMIN_PASSWORD:
                st.session_state.admin_logged_in = True
                st.rerun()
            else:
                st.error("Incorrect username or password.")

    else:
        top = st.columns([3, 1])
        top[0].caption("Live view of ticket status and SLA deadlines.")
        if top[1].button("Log out"):
            st.session_state.admin_logged_in = False
            st.rerun()

        if st.button("🔄 Refresh dashboard"):
            st.rerun()

        try:
            stats = requests.get(f"{API_URL}/stats", timeout=10).json()
            queue = requests.get(f"{API_URL}/queue", timeout=10).json()

            # --- SLA ALERT BANNER: warn about breaching / overdue tickets ---
            overdue_tickets = [t for t in queue if seconds_left(t["sla_due_at"]) < 0]
            soon_tickets = [
                t for t in queue
                if 0 <= seconds_left(t["sla_due_at"]) < 7200
            ]

            if overdue_tickets or soon_tickets:
                parts = []
                if overdue_tickets:
                    parts.append(f"🔴 **{len(overdue_tickets)} ticket(s) OVERDUE**")
                if soon_tickets:
                    parts.append(
                        f"🟠 **{len(soon_tickets)} ticket(s) breaching within 2 hours**"
                    )
                st.error(" &nbsp;|&nbsp; ".join(parts) + " — needs attention!")

                with st.expander("⚠️ See tickets needing attention", expanded=True):
                    for t in overdue_tickets + soon_tickets:
                        st.markdown(
                            f"- **#{t['id']}** {t['subject']} "
                            f"({t['priority']}) — **{time_left(t['sla_due_at'])}** left"
                        )
            else:
                st.success("✅ No tickets near their SLA deadline.")

            st.divider()

            by_status = stats["by_status"]
            m1, m2, m3, m4, m5 = st.columns(5)
            m1.metric("Total", stats["total"])
            m2.metric("To Do", by_status.get("To Do", 0))
            m3.metric("In Progress", by_status.get("In Progress", 0))
            m4.metric("Resolved", by_status.get("Resolved", 0))
            m5.metric("⚠️ Overdue", stats["overdue"])

            st.divider()

            # --- Analytics charts ---
            st.markdown("#### 📊 Analytics")
            ch1, ch2, ch3 = st.columns(3)

            with ch1:
                st.caption("Tickets by category")
                by_cat = stats.get("by_category", {})
                if by_cat:
                    st.bar_chart(
                        pd.DataFrame(
                            {"count": list(by_cat.values())},
                            index=list(by_cat.keys()),
                        )
                    )
                else:
                    st.info("No data yet.")

            with ch2:
                st.caption("Tickets by priority")
                by_pri = stats.get("by_priority", {})
                if by_pri:
                    st.bar_chart(
                        pd.DataFrame(
                            {"count": list(by_pri.values())},
                            index=list(by_pri.keys()),
                        )
                    )
                else:
                    st.info("No data yet.")

            with ch3:
                st.caption("Tickets by status")
                if by_status:
                    st.bar_chart(
                        pd.DataFrame(
                            {"count": list(by_status.values())},
                            index=list(by_status.keys()),
                        )
                    )
                else:
                    st.info("No data yet.")

            st.divider()

            st.markdown("#### SLA breach queue (most urgent first)")
            if not queue:
                st.success("No open tickets. All caught up! 🎉")
            else:
                rows = []
                for t in queue:
                    rows.append({
                        "": sla_flag(t["sla_due_at"]),
                        "ID": t["id"],
                        "Subject": t["subject"],
                        "Category": t["category"],
                        "Priority": t["priority"],
                        "Status": t["status"],
                        "Time left": time_left(t["sla_due_at"]),
                    })
                st.dataframe(
                    pd.DataFrame(rows), use_container_width=True, hide_index=True
                )

            st.divider()

            st.markdown("#### Update ticket status")
            u1, u2, u3 = st.columns([1, 2, 1])
            ticket_id = u1.number_input("Ticket ID", min_value=1, step=1)
            new_status = u2.selectbox(
                "New status", ["To Do", "In Progress", "Resolved"]
            )
            if u3.button("Update", type="primary"):
                r = requests.patch(
                    f"{API_URL}/tickets/{int(ticket_id)}/status",
                    json={"status": new_status},
                    timeout=10,
                )
                if r.status_code == 200:
                    st.success(f"Ticket #{int(ticket_id)} set to '{new_status}'.")
                    st.rerun()
                elif r.status_code == 404:
                    st.error("No ticket with that ID.")
                else:
                    st.error(f"Update failed: {r.text}")

            st.divider()

            # --- Resolve a ticket (admin writes the final resolution) ---
            st.markdown("#### ✍️ Resolve a ticket")
            st.caption(
                "Pick a ticket, get an AI-suggested fix, edit it, and send the "
                "final resolution. Resolved tickets feed back into the knowledge base."
            )

            rid = st.number_input(
                "Ticket ID to resolve", min_value=1, step=1, key="resolve_id"
            )

            colA, colB = st.columns(2)

            if colA.button("Load ticket & suggest fix"):
                t = requests.get(f"{API_URL}/tickets", timeout=10).json()
                match = next((x for x in t if x["id"] == int(rid)), None)
                if not match:
                    st.error("No ticket with that ID.")
                else:
                    st.session_state.resolve_subject = match["subject"]
                    with st.spinner("Getting AI suggestion..."):
                        sresp = requests.post(
                            f"{API_URL}/suggest",
                            json={
                                "subject": match["subject"],
                                "body": match.get("body") or match["subject"],
                            },
                            timeout=120,
                        )
                        draft = (
                            sresp.json().get("draft", "")
                            if sresp.status_code == 200
                            else ""
                        )
                    st.session_state.resolve_draft = draft

            if "resolve_draft" in st.session_state:
                st.write(
                    f"**Resolving:** {st.session_state.get('resolve_subject', '')}"
                )
                final_text = st.text_area(
                    "Final resolution (edit the AI draft before sending)",
                    value=st.session_state.resolve_draft,
                    height=200,
                )
                if st.button("✅ Send resolution & mark Resolved", type="primary"):
                    rr = requests.patch(
                        f"{API_URL}/tickets/{int(rid)}/resolve",
                        json={"resolution": final_text},
                        timeout=10,
                    )
                    if rr.status_code == 200:
                        st.success(f"Ticket #{int(rid)} resolved and saved. ✅")
                        del st.session_state["resolve_draft"]
                        st.rerun()
                    else:
                        st.error(f"Failed: {rr.text}")

        except requests.exceptions.ConnectionError:
            st.error("Could not reach the backend. Is uvicorn running?")