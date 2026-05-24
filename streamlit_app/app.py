import os
import sys

sys.path.insert(0, os.path.dirname(__file__))

import streamlit as st
from utils.ui import inject_css, init_session_state

st.set_page_config(
    page_title="Financial Doc Intelligence",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

init_session_state()
inject_css()

# Redirect to Documents on first load
st.switch_page("pages/1_Documents.py")
