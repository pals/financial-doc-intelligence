import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pandas as pd
import streamlit as st
from utils.ui import inject_css, init_session_state, render_sidebar, page_header, context_bar, no_doc_warning, call_meta
from utils.api import extract_document

st.set_page_config(
    page_title="Extract — Financial Doc Intelligence",
    page_icon="📋",
    layout="wide",
    initial_sidebar_state="expanded",
)

init_session_state()
inject_css()
render_sidebar()
page_header("Extract")

_SCHEMAS = [
    "Financial statement — P&L extraction schema",
    "Financial statement — Balance sheet schema",
    "Insurance policy — Coverage extraction schema",
]

_SCHEMA_MAP = {
    "Financial statement — P&L extraction schema": "pl",
    "Financial statement — Balance sheet schema": "balance_sheet",
    "Insurance policy — Coverage extraction schema": "insurance",
}

if not st.session_state.selected_doc_id:
    no_doc_warning()
    st.stop()

context_bar("Extracting from", "POST /extract")

# ── Schema selector ────────────────────────────────────────
sel_col, btn_col = st.columns([9, 1])

with sel_col:
    schema = st.selectbox("Schema", options=_SCHEMAS, label_visibility="collapsed")

with btn_col:
    extract_btn = st.button("Extract", type="primary", use_container_width=True)

if extract_btn:
    with st.spinner("Extracting structured data…"):
        try:
            result = extract_document(
                st.session_state.selected_doc_id,
                schema_type=_SCHEMA_MAP[schema],
            )
            st.session_state.extract_result = result
            st.session_state.total_cost += result.get("cost_usd", 0.0)
        except Exception as exc:
            st.error(f"Extraction failed: {exc}")

# ── Extraction results ─────────────────────────────────────
if st.session_state.extract_result:
    res = st.session_state.extract_result
    ext: dict = res.get("extraction", {})

    _RED_KEYS = {"liabilit", "debt", "deductible", "cost"}

    def _fmt_val(k: str, v) -> tuple[str, str]:
        """Return (display_string, hex_color) for a field."""
        if v is None:
            return "—", "#1a1a18"
        if isinstance(v, (int, float)):
            display = (
                f"${v / 1_000_000:.1f}M" if abs(v) >= 1_000_000 else f"${v:,.0f}"
            )
            key_lower = k.lower()
            is_red = v < 0 or any(pat in key_lower for pat in _RED_KEYS)
            color = "#A32D2D" if is_red else "#3B6D11"
            return display, color
        return str(v), "#1a1a18"

    # Separate metadata fields from data fields for layout
    _META_KEYS = {"currency", "period", "policy_number", "insured_entity",
                  "coverage_type", "effective_date", "expiry_date"}
    data_rows = [(k, v) for k, v in ext.items() if k not in _META_KEYS]
    meta_rows = [(k, v) for k, v in ext.items() if k in _META_KEYS]

    left_col, right_col = st.columns(2)

    with left_col:
        st.markdown(
            '<div style="border:0.5px solid rgba(0,0,0,0.10);border-radius:8px;padding:12px">'
            '<div style="font-size:11px;font-weight:500;color:#5f5e5a;margin-bottom:8px;'
            'padding-bottom:6px;border-bottom:0.5px solid rgba(0,0,0,0.10);'
            'text-transform:uppercase;letter-spacing:.04em">Extracted Fields</div>',
            unsafe_allow_html=True,
        )
        for k, v in data_rows:
            label = k.replace("_", " ").title()
            display, color = _fmt_val(k, v)
            st.markdown(
                f'<div style="display:flex;justify-content:space-between;align-items:baseline;'
                f'padding:5px 0;font-size:12px;border-bottom:0.5px solid rgba(0,0,0,0.10)">'
                f'<span style="color:#5f5e5a">{label}</span>'
                f'<span style="font-family:\'DM Mono\',monospace;font-size:11px;color:{color}">'
                f'{display}</span></div>',
                unsafe_allow_html=True,
            )
        st.markdown("</div>", unsafe_allow_html=True)

    with right_col:
        st.markdown(
            '<div style="border:0.5px solid rgba(0,0,0,0.10);border-radius:8px;padding:12px">'
            '<div style="font-size:11px;font-weight:500;color:#5f5e5a;margin-bottom:8px;'
            'padding-bottom:6px;border-bottom:0.5px solid rgba(0,0,0,0.10);'
            'text-transform:uppercase;letter-spacing:.04em">Metadata</div>',
            unsafe_allow_html=True,
        )
        for k, v in meta_rows:
            label = k.replace("_", " ").title()
            display = str(v) if v is not None else "—"
            st.markdown(
                f'<div style="display:flex;justify-content:space-between;align-items:baseline;'
                f'padding:5px 0;font-size:12px;border-bottom:0.5px solid rgba(0,0,0,0.10)">'
                f'<span style="color:#5f5e5a">{label}</span>'
                f'<span style="font-family:\'DM Mono\',monospace;font-size:11px;color:#1a1a18">'
                f'{display}</span></div>',
                unsafe_allow_html=True,
            )
        st.markdown(
            f'<div style="display:flex;justify-content:space-between;align-items:baseline;'
            f'padding:5px 0;font-size:12px;border-bottom:0.5px solid rgba(0,0,0,0.10)">'
            f'<span style="color:#5f5e5a">Schema used</span>'
            f'<span style="font-family:\'DM Mono\',monospace;font-size:11px;color:#1a1a18">'
            f'{schema.split(" — ")[0]}</span></div>',
            unsafe_allow_html=True,
        )
        st.markdown("</div>", unsafe_allow_html=True)

    with st.expander("Raw extraction JSON"):
        st.json(ext)

    call_meta(
        res.get("latency_ms", 0),
        res.get("prompt_tokens", 0),
        res.get("completion_tokens", 0),
        res.get("cost_usd", 0.0),
    )
