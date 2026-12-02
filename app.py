
import streamlit as st
import requests
import pandas as pd

# USTAWIENIA
st.set_page_config(
    page_title="Football AI",
    page_icon="⚽",
    layout="wide"
)

st.title("⚽ FOOTBALL AI")
st.subheader("Analiza meczów piłkarskich")

st.info("Wersja testowa – dane z sezonu 2024.")

# LIGI
LEAGUES = {
    "Premier League 🇬🇧": 39,
    "La Liga 🇪🇸": 140,
    "Serie A 🇮🇹": 135,
    "Bundesliga 🇩🇪": 78,
    "Ligue 1 🇫🇷": 61,
    "Ekstraklasa 🇵🇱": 106
}

# POBIERANIE MECZÓW
@st.cache_data(ttl=900)
def get_fixtures(league_id):

    api_key = st.secrets["API_FOOTBALL_KEY"]

    url = "https://v3.football.api-sports.io/fixtures"

    headers = {
        "x-apisports-key": api_key
    }

    params = {
        "league": league_id,
        "season": 2024
    }

    response = requests.get(
        url,
        headers=headers,
        params=params,
        timeout=30
    )

    response.raise_for_status()

    data = response.json()

    if data.get("errors"):
        raise Exception(str(data["errors"]))

    return data.get("response", [])

# WYBÓR LIGI
league_name = st.selectbox(
    "Wybierz ligę:",
    list(LEAGUES.keys())
)

# POBIERANIE
if st.button("⚽ POBIERZ MECZE", use_container_width=True):

    try:

        with st.spinner("Łączenie z API-Football..."):

            fixtures = get_fixtures(
                LEAGUES[league_name]
            )

        if len(fixtures) == 0:

            st.warning("Brak znalezionych meczów.")

        else:

            rows = []

            for match in fixtures:

                fixture = match["fixture"]
                teams = match["teams"]
                goals = match["goals"]

                home_goals = goals["home"]
                away_goals = goals["away"]

                if home_goals is None:
                    result = "Nie rozegrano"
                else:
                    result = f"{home_goals} : {away_goals}"

                rows.append({
                    "Data": fixture["date"],
                    "Gospodarze": teams["home"]["name"],
                    "Goście": teams["away"]["name"],
                    "Wynik": result,
                    "Status": fixture["status"]["long"]
                })

            df = pd.DataFrame(rows)

            df["Data"] = pd.to_datetime(
                df["Data"],
                utc=True
            ).dt.tz_convert(
                "Europe/Warsaw"
            ).dt.strftime(
                "%d.%m.%Y %H:%M"
            )

            st.success(
                f"Znaleziono {len(df)} spotkań!"
            )

            st.dataframe(
                df,
                use_container_width=True,
                hide_index=True
            )

    except KeyError:
        st.error(
            "Nie znaleziono klucza API_FOOTBALL_KEY w Secrets."
        )

    except requests.exceptions.RequestException as error:
        st.error(f"Błąd połączenia: {error}")

    except Exception as error:
        st.error(f"Błąd API: {error}")

# STOPKA
st.divider()

st.caption(
    "FOOTBALL AI | System analizy meczów piłkarskich"
)

st.caption(
    "Prognozy mają charakter szacunkowy i nie gwarantują wyniku."
)





