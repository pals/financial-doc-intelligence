import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import streamlit as st
from utils.ui import inject_css, init_session_state, render_sidebar, page_header, context_bar, no_doc_warning, call_meta
from utils.api import summarize_document

st.set_page_config(
    page_title="Summarize — Financial Doc Intelligence",
    page_icon="📝",
    layout="wide",
    initial_sidebar_state="expanded",
)

init_session_state()
inject_css()
render_sidebar()
page_header("Summarize")

_MODES = [
    "Executive summary (500 words)",
    "Brief overview (100 words)",
    "Risk-focused summary",
]

_MODE_MAP = {
    "Executive summary (500 words)": "executive",
    "Brief overview (100 words)": "brief",
    "Risk-focused summary": "risk_focused",
}

if not st.session_state.selected_doc_id:
    no_doc_warning()
    st.stop()

context_bar("Summarizing", "POST /summarize")

# ── Mode selector ──────────────────────────────────────────
sel_col, btn_col = st.columns([9, 1])

with sel_col:
    mode = st.selectbox("Summary mode", options=_MODES, label_visibility="collapsed")

# Clear stale result when the user switches modes
if st.session_state.get("_last_summarize_mode") != mode:
    st.session_state.summarize_result = None
    st.session_state["_last_summarize_mode"] = mode

with btn_col:
    summarize_btn = st.button("Summarize", type="primary", use_container_width=True)

if summarize_btn:
    with st.spinner("Generating summary…"):
        try:
            result = summarize_document(
                st.session_state.selected_doc_id,
                mode=_MODE_MAP[mode],
            )
            st.session_state.summarize_result = result
            st.session_state.total_cost += result.get("cost_usd", 0.0)
        except Exception as exc:
            st.error(f"Summarization failed: {exc}")

# ── Summary results ────────────────────────────────────────
if st.session_state.summarize_result:
    res = st.session_state.summarize_result
    summary_text: str = res.get("summary", "")
    risk_flags: list[str] = res.get("risk_flags", [])

    # Summary body
    with st.container(border=True):
        st.markdown(
            f'<div style="font-size:13px;line-height:1.7;color:#1a1a18">{summary_text}</div>',
            unsafe_allow_html=True,
        )

    # Risk flags
    if risk_flags:
        bullets = "".join(
            f'<div style="font-size:12px;color:#1a1a18;padding:3px 0;display:flex;'
            f'gap:8px;align-items:flex-start;line-height:1.5">'
            f'<span style="width:4px;height:4px;border-radius:50%;background:#633806;'
            f'flex-shrink:0;margin-top:6px;display:inline-block"></span>{flag}</div>'
            for flag in risk_flags
        )
        st.markdown(
            f'<div style="border:0.5px solid rgba(186,117,23,0.35);border-radius:8px;'
            f'padding:12px;background:#FAEEDA;margin-top:8px">'
            f'<div style="font-size:11px;font-weight:500;color:#633806;margin-bottom:8px;'
            f'text-transform:uppercase;letter-spacing:.04em">Risk flags detected</div>'
            f'{bullets}</div>',
            unsafe_allow_html=True,
        )
    else:
        st.success("No risk flags detected.", icon="✅")

    # RAGAS metrics (placeholders — backend doesn't return these yet)
    st.markdown("<div style='margin-top:8px'>", unsafe_allow_html=True)
    m1, m2 = st.columns(2)
    m1.metric("Summary quality (RAGAS)", "—")
    m2.metric("Faithfulness score", "—")
    st.markdown("</div>", unsafe_allow_html=True)

    call_meta(
        res.get("latency_ms", 0),
        res.get("prompt_tokens", 0),
        res.get("completion_tokens", 0),
        res.get("cost_usd", 0.0),
    )
