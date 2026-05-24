import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import streamlit as st
from utils.ui import inject_css, init_session_state, render_sidebar, page_header
from utils.api import ingest_document, get_status

st.set_page_config(
    page_title="Documents — Financial Doc Intelligence",
    page_icon="📄",
    layout="wide",
    initial_sidebar_state="expanded",
)

init_session_state()
inject_css()
render_sidebar()
page_header("Documents")

docs: list[dict] = st.session_state.docs
total_chunks = sum(d.get("num_chunks", 0) for d in docs)

# ── Stats row ──────────────────────────────────────────────
c1, c2, c3 = st.columns(3)
c1.metric("Documents loaded", len(docs))
c2.metric("Chunks indexed", total_chunks)
c3.metric("Est. cost so far", f"${st.session_state.total_cost:.4f}")

st.markdown("<hr>", unsafe_allow_html=True)

# ── Upload zone ────────────────────────────────────────────
uploaded_files = st.file_uploader(
    "Drop PDFs here or click to browse",
    type=["pdf"],
    accept_multiple_files=True,
    help="Supports PDF · max 50 MB · calls POST /ingest",
)

if uploaded_files:
    if st.button("Upload & Index", type="primary"):
        existing_names = {d["filename"] for d in st.session_state.docs}

        for uf in uploaded_files:
            if uf.name in existing_names:
                st.info(f"{uf.name} is already loaded.", icon="ℹ️")
                continue

            with st.spinner(f"Ingesting {uf.name}…"):
                try:
                    file_bytes = uf.read()
                    resp = ingest_document(file_bytes, uf.name)
                    job_id = resp["job_id"]

                    deadline = time.time() + 120
                    final_status: dict = {}
                    while time.time() < deadline:
                        final_status = get_status(job_id)
                        if final_status["status"] in ("done", "failed"):
                            break
                        time.sleep(2)

                    if final_status.get("status") == "done":
                        doc_id = final_status.get("doc_id") or job_id
                        num_chunks = final_status.get("num_chunks") or 0
                        doc_name = uf.name.rsplit(".", 1)[0]
                        size_mb = round(len(file_bytes) / (1024 * 1024), 1)

                        st.session_state.docs.append(
                            {
                                "doc_id": doc_id,
                                "name": doc_name,
                                "filename": uf.name,
                                "num_chunks": num_chunks,
                                "size_mb": size_mb,
                                "doc_type": "financial statement",
                            }
                        )
                        if st.session_state.selected_doc_id is None:
                            st.session_state.selected_doc_id = doc_id
                            st.session_state.selected_doc_name = doc_name

                        st.success(f"✓ {uf.name} indexed — {num_chunks} chunks")
                    elif final_status.get("status") == "failed":
                        st.error(f"Ingestion failed: {final_status.get('error', 'Unknown error')}")
                    else:
                        st.warning(f"Ingestion timed out for {uf.name}")

                except Exception as exc:
                    st.error(f"Error ingesting {uf.name}: {exc}")

        st.rerun()

# ── Document list ──────────────────────────────────────────
if docs:
    st.markdown("<hr>", unsafe_allow_html=True)
    st.markdown(
        '<div style="font-size:13px;font-weight:500;color:#1a1a18;margin-bottom:.5rem">Loaded Documents</div>',
        unsafe_allow_html=True,
    )

    for i, doc in enumerate(docs):
        is_active = doc["doc_id"] == st.session_state.get("selected_doc_id")
        border_col = "rgba(24,95,165,.35)" if is_active else "rgba(0,0,0,0.10)"
        bg = "#E6F1FB" if is_active else "#fff"

        row_col, action_col = st.columns([11, 1])

        with row_col:
            badge = (
                '<span style="font-size:10px;padding:2px 8px;border-radius:4px;'
                'background:#EAF3DE;color:#27500A;font-weight:500">indexed</span>'
            )
            st.markdown(
                f'<div style="display:flex;align-items:center;gap:10px;padding:10px 14px;'
                f'border:0.5px solid {border_col};border-radius:8px;background:{bg};margin-bottom:4px">'
                f'<div style="width:28px;height:36px;border-radius:3px;background:#FAECE7;'
                f'color:#712B13;display:flex;align-items:center;justify-content:center;'
                f'font-size:9px;font-weight:500;flex-shrink:0">PDF</div>'
                f'<div style="flex:1;min-width:0">'
                f'<div style="font-size:13px;font-weight:500;white-space:nowrap;overflow:hidden;'
                f'text-overflow:ellipsis">{doc["filename"]}</div>'
                f'<div style="font-size:11px;color:#5f5e5a;margin-top:1px">'
                f'{doc.get("size_mb","?")} MB · {doc.get("num_chunks",0)} chunks · '
                f'{doc.get("doc_type","document")} {badge}</div>'
                f'</div></div>',
                unsafe_allow_html=True,
            )

        with action_col:
            if is_active:
                st.markdown(
                    '<div style="color:#185FA5;font-size:12px;padding-top:14px;text-align:center">✓</div>',
                    unsafe_allow_html=True,
                )
            else:
                st.markdown("<div style='padding-top:8px'>", unsafe_allow_html=True)
                if st.button("Select", key=f"doc_sel_{i}"):
                    st.session_state.selected_doc_id = doc["doc_id"]
                    st.session_state.selected_doc_name = doc["name"]
                    st.rerun()
                st.markdown("</div>", unsafe_allow_html=True)
