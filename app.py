
import streamlit as st
import requests
import pandas as pd
from datetime import date, timedelta

st.set_page_config(
    page_title="Football AI",
    page_icon="⚽",
    layout="wide"
)

st.title("⚽ Football AI")
st.subheader("Automatyczne pobieranie meczów")

LEAGUES = {
    "Premier League 🇬🇧": 39,
    "La Liga 🇪🇸": 140,
    "Serie A 🇮🇹": 135,
    "Bundesliga 🇩🇪": 78,
    "Ligue 1 🇫🇷": 61,
    "Ekstraklasa 🇵🇱": 106
}


@st.cache_data(ttl=900)
def get_fixtures(league_id):
    api_key = st.secrets["API_FOOTBALL_KEY"]

    url = "https://v3.football.api-sports.io/fixtures"

    headers = {
        "x-apisports-key": api_key
    }

    today = date.today()

    params = {
        "from": today.isoformat(),
        "to": (today + timedelta(days=14)).isoformat(),
        "timezone": "Europe/Warsaw"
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

    fixtures = data.get("response", [])

    selected_fixtures = [
        match for match in fixtures
        if match.get("league", {}).get("id") == league_id
    ]

    return selected_fixtures


league_name = st.selectbox(
    "Wybierz ligę:",
    list(LEAGUES.keys())
)

if st.button("⚽ POBIERZ MECZE", use_container_width=True):

    try:
        with st.spinner("Pobieram mecze z API-Football..."):

            fixtures = get_fixtures(
                LEAGUES[league_name]
            )

        if not fixtures:
            st.warning(
                "Nie znaleziono meczów w wybranej lidze "
                "w ciągu najbliższych 14 dni."
            )

        else:
            rows = []

            for match in fixtures:

                home = match["teams"]["home"]["name"]
                away = match["teams"]["away"]["name"]

                home_goals = match["goals"]["home"]
                away_goals = match["goals"]["away"]

                if home_goals is not None and away_goals is not None:
                    result = f"{home_goals} : {away_goals}"
                else:
                    result = "-"

                rows.append({
                    "Data": match["fixture"]["date"],
                    "Gospodarze": home,
                    "Goście": away,
                    "Wynik": result,
                    "Status": match["fixture"]["status"]["long"]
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
                f"Znaleziono {len(df)} meczów!"
            )

            st.dataframe(
                df,
                use_container_width=True,
                hide_index=True
            )

    except KeyError:
        st.error(
            "Brakuje klucza API_FOOTBALL_KEY. "
            "Sprawdź Streamlit Secrets."
        )

    except requests.exceptions.RequestException as e:
        st.error(f"Błąd połączenia: {e}")

    except Exception as e:
        st.error(f"Błąd API: {e}")


st.divider()

st.caption(
    "Football AI | Dane meczowe z API-Football"
)

st.caption(
    "Prognozy piłkarskie mają charakter szacunkowy."
)





