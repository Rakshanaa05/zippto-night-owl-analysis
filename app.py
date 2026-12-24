"""Streamlit entry point. The same interactive view runs offline in Dashboard.html."""
from pathlib import Path
import streamlit as st
import streamlit.components.v1 as components

st.set_page_config(page_title='Zippto | Night Owl',page_icon='🌙',layout='wide',initial_sidebar_state='collapsed')
st.markdown("""<style>
[data-testid="stMainBlockContainer"]{padding:0.6rem 0.6rem 0;max-width:1600px}
[data-testid="stHeader"]{background:transparent;height:0;pointer-events:none}
[data-testid="stToolbar"]{pointer-events:auto}
</style>""",unsafe_allow_html=True)
page = Path(__file__).with_name('Dashboard.html').read_text(encoding='utf-8')
components.html(page, height=1230, scrolling=True)
