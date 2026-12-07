import streamlit as st 
from supabase import create_client 
import requests

st.title("Student Dashboard")

if "id" not in st.session_state:
    st.warning("Please login first")
    st.stop()

if st.session_state.get("role") != "Student":
    st.error("Access denied")
    st.stop()