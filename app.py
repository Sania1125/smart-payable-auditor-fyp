"""Streamlit entry point for the Smart Payable Auditor demo."""

from html import escape
from pathlib import Path

import plotly.express as px
import streamlit as st
import streamlit.components.v1 as components

from audit import answer, load_ledger, money, vendor_counts

ROOT = Path(__file__).resolve().parent
QUESTIONS = [
    "Summarize the audit", "High-risk vendors", "Duplicate invoices",
    "Late payments", "Missing PO numbers", "Total payable",
]

st.set_page_config(page_title="Smart Payable Auditor", page_icon="📊", layout="wide")


@st.cache_data
def read_ledger(path, modified):
    return load_ledger(path)


path = ROOT / "data" / "payables.csv"
try:
    ledger_version = path.stat().st_mtime_ns if path.exists() else None
    ledger = read_ledger(path, ledger_version)
except (OSError, ValueError, KeyError) as error:
    st.error(f"Could not read the simulated ledger: {error}")
    st.stop()

ledger_version = ledger_version or path.stat().st_mtime_ns


@st.fragment(run_every="5s")
def monitor_ledger():
    try:
        if path.stat().st_mtime_ns != ledger_version:
            st.rerun()
    except OSError:
        st.warning("The invoice file is temporarily unavailable.")


st.title("Smart Payable Auditor")
st.caption("SIMULATED DATA  ·  PKR  ·  PAYABLES REVIEW")
flagged = ledger.loc[ledger["risk_score"].gt(0)].sort_values(
    ["risk_score", "amount_pkr"], ascending=False
)
left, right = st.columns([7, 3], gap="large")

with left:
    metrics = st.columns(4)
    metrics[0].metric("Total payable", money(ledger["amount_pkr"]), help="Gross invoice value across all records.")
    metrics[1].metric("Flagged invoices", f"{len(flagged):,}")
    metrics[2].metric("Late payments", f"{ledger['late'].sum():,}")
    metrics[3].metric("Duplicates", f"{ledger['duplicate'].sum():,}")
    st.caption(f"Outstanding unpaid value · {money(ledger.loc[ledger['payment_date'].isna(), 'amount_pkr'])}")

    st.subheader("Monthly invoice value")
    monthly = (ledger.groupby(ledger["invoice_date"].dt.to_period("M"))["amount_pkr"]
               .sum().rename_axis("month").reset_index())
    monthly["month"] = monthly["month"].astype(str)
    trend = px.area(monthly, x="month", y="amount_pkr", markers=True,
                    labels={"month": "Invoice month", "amount_pkr": "PKR"},
                    color_discrete_sequence=["#58baff"])
    trend.update_layout(height=255, margin=dict(l=10, r=10, t=10, b=10))
    st.plotly_chart(trend)

    risk_col, vendor_col = st.columns(2)
    with risk_col:
        st.subheader("Risk distribution")
        distribution = ledger["risk_flag"].value_counts().rename_axis("risk").reset_index(name="invoices")
        risk = px.pie(distribution, names="risk", values="invoices", color="risk", hole=.60,
                      color_discrete_map={"High": "#fb7185", "Medium": "#fbbf24", "Low": "#58baff"})
        risk.update_layout(height=265, margin=dict(l=10, r=10, t=10, b=10))
        st.plotly_chart(risk)
    with vendor_col:
        st.subheader("Top risky vendors")
        vendors = vendor_counts(ledger).head(5).iloc[::-1]
        bars = px.bar(vendors, x="high_risk", y="vendor", orientation="h",
                      labels={"high_risk": "High-risk invoices", "vendor": ""},
                      color_discrete_sequence=["#58baff"], text_auto=True)
        bars.update_layout(height=265, margin=dict(l=10, r=10, t=10, b=10))
        st.plotly_chart(bars)

    st.subheader("Flagged invoices")
    st.caption("Ranked by risk score, then invoice amount. Each flag has a reason for review.")
    columns = ["record_id", "invoice_number", "vendor", "department", "amount_pkr",
               "due_date", "payment_date", "risk_flag", "reasons"]
    st.dataframe(flagged[columns], hide_index=True, height=325,
                 column_config={"amount_pkr": st.column_config.NumberColumn("Amount (PKR)", format="%.2f"),
                                "due_date": st.column_config.DateColumn("Due date"),
                                "payment_date": st.column_config.DateColumn("Paid on")})

with right:
    st.subheader("Audit assistant")
    monitor_ledger()
    if "audit_chat" not in st.session_state:
        st.session_state.audit_chat = []
    if "avatar_reply" not in st.session_state:
        st.session_state.avatar_reply = 0

    def submit(question):
        try:
            current = read_ledger(path, path.stat().st_mtime_ns)
            reply = answer(question, current)
        except (OSError, ValueError, KeyError):
            reply = "I couldn't read the current audit data. Please check the invoice file."
        st.session_state.audit_chat.extend([("user", question), ("assistant", reply)])
        st.session_state.avatar_reply += 1

    avatar = (ROOT / "assets" / "avatar.html").read_text(encoding="utf-8")
    avatar = avatar.replace("__REPLY_ID__", str(st.session_state.avatar_reply))
    components.html(avatar, height=195)
    st.caption("Checks the invoice file every 5 seconds while this page is open. Ask about invoices, departments, vendors or audit rules.")
    suggested = st.columns(2)
    for index, question in enumerate(QUESTIONS):
        suggested[index % 2].button(question, on_click=submit, args=(question,), use_container_width=True)

    with st.container(height=340, border=True):
        if not st.session_state.audit_chat:
            st.write("Select a question above or type one below.")
        for role, message in st.session_state.audit_chat:
            with st.chat_message(role):
                if role == "user":
                    st.markdown(escape(message))
                else:
                    st.markdown(message)

    def submit_input():
        question = st.session_state.audit_question.strip()
        if question:
            submit(question)

    st.chat_input("Ask about the audit", key="audit_question", on_submit=submit_input)
