
import streamlit as st
from model import analyze_match

st.set_page_config(
    page_title="Football AI",
    page_icon="⚽",
    layout="wide"
)

st.title("⚽ FOOTBALL AI")
st.subheader("System analizy meczów piłkarskich")

st.divider()

st.header("Analiza spotkania")

col1, col2 = st.columns(2)

with col1:
    home = st.text_input("Gospodarze", "Real Madrid")
    home_xg = st.number_input(
        "Oczekiwane gole gospodarzy (xG)",
        min_value=0.1,
        max_value=5.0,
        value=1.6
    )

with col2:
    away = st.text_input("Goście", "FC Barcelona")
    away_xg = st.number_input(
        "Oczekiwane gole gości (xG)",
        min_value=0.1,
        max_value=5.0,
        value=1.2
    )

if st.button("⚡ ANALIZUJ MECZ", use_container_width=True):
    if home.strip() and away.strip():
        result = analyze_match(home_xg, away_xg)

        st.header(f"{home} vs {away}")

        a, b, c = st.columns(3)

        a.metric("Wygrana gospodarzy", f"{result['home_win']}%")
        b.metric("Remis", f"{result['draw']}%")
        c.metric("Wygrana gości", f"{result['away_win']}%")

        st.metric(
            "Powyżej 2,5 gola",
            f"{result['over_2_5']}%"
        )

        st.warning(
            "To szacunki modelu matematycznego, "
            "nie gwarancja wyniku."
        )
    else:
        st.error("Wpisz obie drużyny.")

st.divider()
st.caption("Football AI | Version 1.0")


