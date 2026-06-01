import streamlit as st
import psycopg2
from CORE.config import DB_CONFIG

@st.cache_resource(ttl=600) # Renueva la conexión automáticamente cada 10 minutos
def get_db_connection():
    """Mantiene la conexión abierta hacia AWS us-east-1"""
    return psycopg2.connect(**DB_CONFIG)