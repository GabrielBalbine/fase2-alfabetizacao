"""Entrada da versão pública do painel (Vercel): o Streamlit como app ASGI, só com o retrato."""
import os
from pathlib import Path

import streamlit as st

os.environ["PAINEL_SOMENTE_RETRATO"] = "1"  # nunca lê nem grava no BigQuery, mesmo sem a variável no projeto
app = st.App(str(Path(__file__).resolve().parent / "src" / "painel" / "app.py"))
