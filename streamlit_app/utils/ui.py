import os

import streamlit as st

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

_DOC_COLORS = ["#0F6E56", "#185FA5", "#854F0B", "#534AB7", "#A32D2D", "#5f5e5a"]

_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:opsz,wght@9..40,400;9..40,500&family=DM+Mono:wght@400&display=swap');

html, body, [class*="css"], .stMarkdown p, .stTextArea textarea, .stSelectbox select {
    font-family: 'DM Sans', system-ui, sans-serif !important;
}

/* Sidebar */
section[data-testid="stSidebar"] {
    background: #f7f7f5 !important;
}
section[data-testid="stSidebar"] > div:first-child {
    border-right: 0.5px solid rgba(0,0,0,0.10);
    padding-top: 0.75rem;
}

/* Main content */
.block-container {
    padding-top: 1.25rem !important;
    padding-bottom: 2rem !important;
}

/* Metric cards */
[data-testid="metric-container"] {
    background: #f7f7f5 !important;
    border: 0.5px solid rgba(0,0,0,0.10) !important;
    border-radius: 8px !important;
    padding: 12px 16px !important;
}

/* Primary button */
.stButton button[kind="primary"] {
    background: #534AB7 !important;
    border-color: #534AB7 !important;
    color: #fff !important;
    font-weight: 500 !important;
    border-radius: 8px !important;
    font-family: 'DM Sans', sans-serif !important;
}
.stButton button[kind="primary"]:hover {
    background: #3C3489 !important;
    border-color: #3C3489 !important;
}

/* Pill / secondary buttons */
.stButton button[kind="secondary"] {
    border-radius: 20px !important;
    font-size: 11px !important;
    border: 0.5px solid rgba(0,0,0,0.18) !important;
    background: transparent !important;
    color: #5f5e5a !important;
    font-family: 'DM Sans', sans-serif !important;
}
.stButton button[kind="secondary"]:hover {
    background: #f7f7f5 !important;
    color: #1a1a18 !important;
}

/* File uploader */
[data-testid="stFileUploader"] > div:first-child {
    border: 1.5px dashed rgba(0,0,0,0.18) !important;
    border-radius: 12px !important;
    background: #fff !important;
    transition: border-color .15s, background .15s;
}
[data-testid="stFileUploader"] > div:first-child:hover {
    background: #f7f7f5 !important;
    border-color: #534AB7 !important;
}

/* Selectbox */
[data-testid="stSelectbox"] div[data-baseweb="select"] > div {
    border: 0.5px solid rgba(0,0,0,0.18) !important;
    border-radius: 8px !important;
    font-size: 12px !important;
    background: #fff !important;
}

/* Text area */
.stTextArea textarea {
    border: 0.5px solid rgba(0,0,0,0.18) !important;
    border-radius: 8px !important;
    font-size: 13px !important;
    color: #1a1a18 !important;
    background: #fff !important;
    resize: none !important;
}
.stTextArea textarea:focus {
    border-color: #534AB7 !important;
    box-shadow: none !important;
}

/* Sidebar radio doc selector */
[data-testid="stSidebar"] [data-testid="stRadio"] label {
    font-size: 12px !important;
    color: #5f5e5a !important;
}

/* Divider */
hr { border: none; border-top: 0.5px solid rgba(0,0,0,0.10) !important; margin: 0.75rem 0 !important; }
</style>
"""


def inject_css() -> None:
    st.markdown(_CSS, unsafe_allow_html=True)


def init_session_state() -> None:
    defaults: dict = {
        "selected_doc_id": None,
        "selected_doc_name": None,
        "docs": [],
        "api_base": os.getenv("API_BASE", "http://localhost:8000"),
        "api_key": os.getenv("API_KEY", ""),
        "total_cost": 0.0,
        "query_text": "",
        "query_result": None,
        "extract_result": None,
        "summarize_result": None,
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v


def render_sidebar() -> None:
    from utils.api import get_health  # local import to avoid circular issues

    with st.sidebar:
        st.markdown(
            """
            <div style="padding:.5rem 0 1rem;border-bottom:0.5px solid rgba(0,0,0,0.10);margin-bottom:.75rem">
              <div style="font-size:13px;font-weight:500;color:#1a1a18">Financial Doc Intelligence</div>
              <div style="font-size:11px;color:#9c9a92;margin-top:2px">RAG Pipeline · v1.0</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        docs: list[dict] = st.session_state.get("docs", [])

        if docs:
            st.markdown(
                '<div style="font-size:11px;color:#9c9a92;padding:6px 0 4px;'
                'letter-spacing:.03em;text-transform:uppercase">Loaded docs</div>',
                unsafe_allow_html=True,
            )
            for i, doc in enumerate(docs):
                color = _DOC_COLORS[i % len(_DOC_COLORS)]
                is_sel = doc["doc_id"] == st.session_state.get("selected_doc_id")
                bg = "#E6F1FB" if is_sel else "transparent"
                text_col = "#0C447C" if is_sel else "#5f5e5a"
                st.markdown(
                    f'<div style="display:flex;align-items:center;gap:6px;padding:5px 10px;'
                    f'border-radius:8px;font-size:12px;background:{bg};color:{text_col}">'
                    f'<span style="width:6px;height:6px;border-radius:50%;background:{color};'
                    f'flex-shrink:0;display:inline-block"></span>{doc["name"]}</div>',
                    unsafe_allow_html=True,
                )
                if not is_sel:
                    if st.button("Select", key=f"sb_sel_{i}", use_container_width=False):
                        st.session_state.selected_doc_id = doc["doc_id"]
                        st.session_state.selected_doc_name = doc["name"]
                        st.rerun()

        st.markdown("<hr>", unsafe_allow_html=True)

        health = get_health()
        is_ok = health.get("status") == "ok"
        dot = "#3B6D11" if is_ok else "#A32D2D"
        label = "API connected" if is_ok else "API offline"
        total_chunks = sum(d.get("num_chunks", 0) for d in docs)

        st.markdown(
            f'<div style="font-size:11px;color:#9c9a92;line-height:2">'
            f'<div><span style="width:7px;height:7px;border-radius:50%;background:{dot};'
            f'display:inline-block;margin-right:5px;vertical-align:middle"></span>{label}</div>'
            f'<div>{len(docs)} docs · {total_chunks} chunks</div></div>',
            unsafe_allow_html=True,
        )

        with st.expander("⚙ Settings"):
            new_base = st.text_input("API Base URL", value=st.session_state.api_base)
            if new_base != st.session_state.api_base:
                st.session_state.api_base = new_base
            new_key = st.text_input("API Key", value=st.session_state.api_key, type="password")
            if new_key != st.session_state.api_key:
                st.session_state.api_key = new_key


def page_header(title: str) -> None:
    doc_name = st.session_state.get("selected_doc_name") or "—"
    st.markdown(
        f'<div style="display:flex;align-items:center;justify-content:space-between;'
        f'padding:.65rem 0 1rem;border-bottom:0.5px solid rgba(0,0,0,0.10);margin-bottom:1rem">'
        f'<div style="font-size:14px;font-weight:500;color:#1a1a18">{title}</div>'
        f'<div style="font-size:12px;color:#5f5e5a;display:flex;align-items:center;gap:14px">'
        f'<span style="color:#185FA5">{doc_name} selected</span>'
        f'<span>FAISS · vector index</span></div></div>',
        unsafe_allow_html=True,
    )


def context_bar(label: str, endpoint: str) -> None:
    doc_name = st.session_state.get("selected_doc_name") or "No document selected"
    st.markdown(
        f'<div style="display:flex;align-items:center;gap:8px;padding:8px 12px;'
        f'background:#E6F1FB;border-radius:8px;font-size:12px;color:#0C447C;margin-bottom:12px">'
        f'<svg width="14" height="14" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5">'
        f'<rect x="2" y="3" width="12" height="10" rx="1.5"/></svg>'
        f'<span>{label}: <strong>{doc_name}</strong> — calls '
        f'<code style="font-size:11px;background:rgba(24,95,165,0.12);padding:1px 5px;'
        f'border-radius:3px;font-family:monospace">{endpoint}</code></span></div>',
        unsafe_allow_html=True,
    )


def no_doc_warning() -> None:
    st.warning(
        "No document selected. Upload and index a document on the **Documents** page first.",
        icon="⚠️",
    )


def call_meta(latency_ms: float, prompt_tokens: int, completion_tokens: int, cost_usd: float) -> None:
    total_tokens = prompt_tokens + completion_tokens
    st.caption(
        f"Latency: {latency_ms / 1000:.1f}s  ·  "
        f"Tokens: {total_tokens:,}  ·  "
        f"Cost: ${cost_usd:.4f}"
    )
