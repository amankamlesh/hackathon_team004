# Web UI - Streamlit interface for the Case & Precedent Finder Assistant
#
# Run:  streamlit run app/main.py
# The app opens automatically at http://localhost:8501

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

import streamlit as st
from triage_service import get_triage_service

# --------------------------------------------------------------------- #
# Page config
# --------------------------------------------------------------------- #
st.set_page_config(
    page_title="Case & Precedent Finder",
    page_icon="🔍",
    layout="wide",
)

# --------------------------------------------------------------------- #
# Cached service (loads JSON once)
# --------------------------------------------------------------------- #
@st.cache_resource
def load_service():
    data_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data")
    return get_triage_service(os.path.abspath(data_dir))


service = load_service()

# --------------------------------------------------------------------- #
# Sidebar
# --------------------------------------------------------------------- #
st.sidebar.title("🔍 Case & Precedent Finder")
st.sidebar.markdown(
    "AI-assisted triage companion for TSRs. Parses a new customer problem "
    "statement and surfaces ranked precedents across **four** knowledge "
    "sources: resolved cases, active cases, known bugs, and playbooks."
)
st.sidebar.divider()
st.sidebar.caption("**Three-Stage Lifecycle**\n\n"
                   "1️⃣ Signal Extraction\n\n"
                   "2️⃣ Multi-Source Retrieval\n\n"
                   "3️⃣ Synthesis & Guidance")
st.sidebar.divider()

# Sample tickets for one-click demo
SAMPLES = {
    "🎬 Scenario 1 — Historical case + playbook (v4.2 batch stall)":
        ("Since upgrading our gateway nodes to v4.2 last night, nightly batch syncs "
         "stall at 80% with a timeout warning, even though CPU and memory look normal.",
         "v4.2", "gateway"),
    "🎬 Scenario 2 — Active incident / concurrent case (v4.3 sync resets)":
        ("Intermittent sync failures with connection reset on our gateway nodes.",
         "", "gateway"),
    "🎬 Scenario 3 — Novel issue, newer version (v5.0 memory leak)":
        ("Completely novel storage anomaly on v5.0 with strange memory leaks.",
         "v5.0", "storage"),
    "🎬 Scenario 4 — Empty / unrelated ticket":
        ("The dashboard color looks wrong after the weekend.", "", ""),
}

sample_choice = st.sidebar.selectbox(
    "Load a demo ticket:",
    ["— choose —"] + list(SAMPLES.keys()),
)

# --------------------------------------------------------------------- #
# Intake form
# --------------------------------------------------------------------- #
st.title("🔍 Case & Precedent Finder Assistant")
st.markdown("Paste a customer problem statement — get ranked, explainable precedents in seconds.")

default_text, default_v, default_c = "", "", ""
if sample_choice != "— choose —":
    default_text, default_v, default_c = SAMPLES[sample_choice]

with st.form("triage_form", clear_on_submit=False):
    problem = st.text_area("Customer Problem Statement", value=default_text,
                           height=130,
                           placeholder='e.g. "Since upgrading our gateway nodes to v4.2, '
                                       'nightly batch syncs stall at 80% with a timeout warning..."')
    col1, col2 = st.columns(2)
    with col1:
        version_in = st.text_input("Product Version (optional — auto-detected if blank)",
                                   value=default_v, placeholder="e.g. v4.2")
    with col2:
        component_in = st.text_input("Component (optional — auto-detected if blank)",
                                     value=default_c, placeholder="e.g. gateway")
    submitted = st.form_submit_button("🔎 Find Precedents", type="primary", use_container_width=True)

# --------------------------------------------------------------------- #
# Triage
# --------------------------------------------------------------------- #
if submitted:
    if not problem.strip():
        st.error("Please enter a customer problem statement first.")
        st.stop()

    with st.spinner("Running 3-stage triage: signal extraction → multi-source retrieval → ranking & synthesis…"):
        result = service.triage_problem(
            problem,
            version=version_in.strip() or None,
            component=component_in.strip() or None,
        )

    signals = result["signals"]
    cards = result["precedent_cards"]
    summary = result["retrieval_summary"]
    alerts = result["concurrent_incident_alerts"]

    # ------------------------- STAGE 1 panel ------------------------- #
    st.subheader("📡 Stage 1 — Extracted Diagnostic Signals")
    s1, s2, s3 = st.columns(3)
    with s1:
        st.metric("Product Version", signals.get("product_version") or "not detected")
        st.metric("Symptom Type", (signals.get("symptom_type") or "—").title())
    with s2:
        st.metric("Component", (signals.get("component") or "not detected").title())
        n_sym = len(signals.get("symptoms", []))
        st.metric("Symptoms Found", n_sym)
    with s3:
        st.metric("Search Keywords", len(signals.get("match_keywords", [])))
        st.metric("Recent Changes", len(signals.get("recent_changes", [])))

    with st.expander("Raw signal detail"):
        st.json(signals)

    st.divider()

    # ------------------------- Guardrail banners --------------------- #
    if result.get("novel_issue"):
        st.warning(
            "⚠️ **Novel-issue guardrail active** — no verified strong match exists in any "
            "knowledge source. Recommendations below are limited to the closest diagnostic "
            "playbooks and data-collection steps. **Do not assume a root cause.**"
        )

    for a in alerts:
        st.error(
            f"🚨 **CONCURRENT INCIDENT ALERT** — Active peer case **{a['case_id']}** "
            f"({a.get('severity', 'S?')}, version {a.get('version', '?')}) reports the same "
            f"issue: *{a['symptoms']}*.  \n"
            f"Another TSR is already investigating — **link your case and coordinate** "
            f"instead of starting a parallel investigation. Shared signals: "
            f"`{', '.join(a['shared_signals'])}`"
        )

    # ------------------------- Results workspace --------------------- #
    st.subheader("🗂️ Stage 2 & 3 — Ranked Precedents Across Four Sources")
    st.caption(f"Retrieved {summary['total_candidates']} candidates: "
               f"{summary['resolved_cases']} resolved · {summary['known_bugs']} bugs · "
               f"{summary['playbooks']} playbooks · {summary['open_cases']} open cases")

    def render_card(card, icon):
        conf = card["confidence"]
        conf_color = "🟢" if conf >= 60 else ("🟡" if conf >= 35 else "🔴")
        with st.container(border=True):
            top = st.columns([0.72, 0.14, 0.14])
            with top[0]:
                st.markdown(f"### {icon} {card['title']}")
                st.markdown(f"**Why this matched:** {card['why_matched']}")
            with top[1]:
                st.metric("Confidence", f"{conf}%", help="Rank score + verification status, "
                                                          "capped for version drift & unverified fixes")
                st.caption(f"{conf_color} {'high' if conf >= 60 else 'medium' if conf >= 35 else 'low'}")
            with top[2]:
                st.caption(f"**Version**  \n{card.get('product_version') or 'N/A'}")
                st.caption(f"**Status**  \n{card.get('verification_status', '?')}")

            if card["key_differences"]:
                st.markdown("**⚠️ Watch out for:**")
                for d in card["key_differences"]:
                    st.markdown(f"- {d}")

            if card["next_steps"]:
                st.markdown("**✅ Next steps (extracted from source record):**")
                for i, step in enumerate(card["next_steps"], 1):
                    st.markdown(f"{i}. {step}")
            else:
                st.info("No explicit steps in the source record — review the source document "
                        "directly (grounding rule: no invented steps).")

            c = card["source_citation"]
            st.caption(f"📎 Citation: `{c['id']}` · type={c['type']} · v{c['version']} · "
                       f"status={c['status']} · dated {c['date']}")

    tabs = st.tabs(["📋 Resolved Cases", "🐛 Known Bugs", "📖 Playbooks",
                    "⚡ Active Cases", "🔝 All Ranked"])

    by_type = {
        "case": [c for c in cards if c["item_type"] == "case"],
        "bug": [c for c in cards if c["item_type"] == "bug"],
        "playbook": [c for c in cards if c["item_type"] == "playbook"],
    }

    with tabs[0]:
        items = by_type["case"]
        if items:
            for card in items:
                render_card(card, "📋")
        else:
            st.info("No resolved cases matched this ticket.")

    with tabs[1]:
        items = by_type["bug"]
        if items:
            for card in items:
                render_card(card, "🐛")
        else:
            st.info("No known bugs matched this ticket.")

    with tabs[2]:
        items = by_type["playbook"]
        if items:
            for card in items:
                render_card(card, "📖")
        else:
            st.info("No playbooks matched this ticket.")

    with tabs[3]:
        if alerts:
            st.markdown("**Peer cases already being investigated:**")
            for a in alerts:
                st.markdown(f"- 🚨 `{a['case_id']}` — {a['symptoms']} "
                            f"(version {a.get('version')}, {a.get('severity')}, status: {a.get('status')})")
        active = result.get("active_cases", [])
        if active:
            st.markdown("**All currently open cases:**")
            for case in active:
                st.markdown(f"- `{case.get('case_id')}` — {case.get('symptoms')} "
                            f"(v{case.get('product_version')}, status: {case.get('status')})")
        if not alerts and not active:
            st.info("No active peer cases — you may be the first to see this issue.")

    with tabs[4]:
        if cards:
            for card in cards:
                render_card(card, "🔝")
        else:
            st.warning(
                "No candidates found at all. This is a **fully novel issue** — "
                "escalate to engineering with collected diagnostics."
            )

    # ------------------------- Feedback loop ------------------------- #
    st.divider()
    st.subheader("🔁 TSR Feedback Loop")
    fb1, fb2 = st.columns([0.6, 0.4])
    with fb1:
        helpful = st.radio(
            "Were these precedents helpful?",
            ["—", "✅ Helpful / confirmed fix", "❌ Not helpful", "🕳️ Flag knowledge gap (no bug/playbook exists)"],
            horizontal=True,
        )
    with fb2:
        st.caption("Feedback is logged to `data/feedback_log.jsonl` for knowledge-gap tracking.")

    if helpful and helpful != "—":
        import json
        from datetime import datetime
        log_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data",
                                "feedback_log.jsonl")
        entry = {
            "timestamp": datetime.now().isoformat(),
            "ticket_snippet": problem[:120],
            "verdict": helpful,
            "top_card": cards[0]["record_id"] if cards else None,
            "n_cards": len(cards),
        }
        with open(log_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry) + "\n")
        st.success(f"Logged: {helpful}")
else:
    st.info("👈 Load a demo ticket from the sidebar or paste your own, then press **Find Precedents**.")
