import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import streamlit as st
from utils.ui import inject_css, init_session_state, render_sidebar, page_header, context_bar, no_doc_warning, call_meta
from utils.api import query_document

st.set_page_config(
    page_title="Query — Financial Doc Intelligence",
    page_icon="🔍",
    layout="wide",
    initial_sidebar_state="expanded",
)

init_session_state()
inject_css()
render_sidebar()
page_header("Query")

_SUGGESTIONS = [
    ("Net revenue FY2023", "What was the net revenue for FY2023?"),
    ("Debt-to-equity ratio", "What is the debt-to-equity ratio?"),
    ("Risk factors", "What are the main risk factors?"),
    ("Gross margin YoY", "How did gross margin change year over year?"),
]

if not st.session_state.selected_doc_id:
    no_doc_warning()
    st.stop()

context_bar("Querying", "POST /query")

# ── Suggestion pills ───────────────────────────────────────
cols = st.columns(4)
for i, (col, (label, full_q)) in enumerate(zip(cols, _SUGGESTIONS)):
    with col:
        if st.button(label, key=f"pill_{i}"):
            st.session_state.query_text = full_q
            st.session_state.query_result = None
            st.rerun()

# ── Query input ────────────────────────────────────────────
q_col, btn_col = st.columns([9, 1])

with q_col:
    query = st.text_area(
        "Question",
        value=st.session_state.query_text,
        height=80,
        placeholder="Ask anything about the document\ne.g. What was the net revenue for FY2023?",
        label_visibility="collapsed",
    )

with btn_col:
    st.markdown("<div style='height:4px'></div>", unsafe_allow_html=True)
    ask = st.button("Ask", type="primary", use_container_width=True)

if ask:
    if not query.strip():
        st.warning("Please enter a question.")
    else:
        st.session_state.query_text = query
        with st.spinner("Querying document…"):
            try:
                result = query_document(st.session_state.selected_doc_id, query)
                st.session_state.query_result = result
                st.session_state.total_cost += result.get("cost_usd", 0.0)
            except Exception as exc:
                st.error(f"Query failed: {exc}")

# ── Answer card ────────────────────────────────────────────
if st.session_state.query_result:
    res = st.session_state.query_result

    st.markdown(
        '<div style="border:0.5px solid rgba(0,0,0,0.10);border-radius:12px;overflow:hidden;margin-top:4px">'
        '<div style="padding:8px 16px;background:#f7f7f5;border-bottom:0.5px solid rgba(0,0,0,0.10);'
        'display:flex;align-items:center;justify-content:space-between">'
        '<span style="font-size:11px;font-weight:500;color:#5f5e5a">Answer</span>'
        '<span style="font-size:10px;padding:2px 8px;border-radius:4px;'
        'background:#EAF3DE;color:#27500A;font-weight:500">grounded</span>'
        '</div>',
        unsafe_allow_html=True,
    )

    with st.container():
        st.markdown(
            f'<div style="padding:14px 16px;font-size:13px;line-height:1.65;color:#1a1a18">'
            f'{res["answer"]}</div>',
            unsafe_allow_html=True,
        )

    st.markdown("</div>", unsafe_allow_html=True)

    call_meta(
        res.get("latency_ms", 0),
        res.get("prompt_tokens", 0),
        res.get("completion_tokens", 0),
        res.get("cost_usd", 0.0),
    )
