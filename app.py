
import streamlit as st
import pandas as pd
import requests

st.set_page_config(
    page_title="Football AI",
    page_icon="⚽",
    layout="wide"
)

st.title("⚽ Football AI")
st.subheader("Inteligentna analiza meczów piłkarskich")

st.info("Witaj w Football AI!")

team1 = st.text_input("Pierwsza drużyna")
team2 = st.text_input("Druga drużyna")

if st.button("Analizuj mecz"):
    if team1 and team2:
        st.write(f"Analiza: {team1} vs {team2}")
        st.warning("Moduł analizy AI będzie uruchomiony w kolejnym etapie.")
    else:
        st.error("Wpisz nazwy obu drużyn.")

st.divider()
st.caption("Football AI – wersja rozwojowa")
