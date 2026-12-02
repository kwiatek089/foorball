
import streamlit as st
import requests
import pandas as pd

st.set_page_config(page_title="Football AI", page_icon="⚽", layout="wide")

st.title("⚽ Football AI")
st.write("Analiza meczów piłkarskich")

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

    params = {
        "league": league_id,
        "season": 2026,
        "next": 10
    }

    response = requests.get(
        url,
        headers=headers,
        params=params,
        timeout=20
    )

    response.raise_for_status()
    data = response.json()

    if data.get("errors"):
        raise Exception(str(data["errors"]))

    return data.get("response", [])

league_name = st.selectbox(
    "Wybierz ligę:",
    list(LEAGUES.keys())
)

if st.button("Pobierz mecze ⚽"):
    try:
        with st.spinner("Pobieram mecze..."):
            fixtures = get_fixtures(LEAGUES[league_name])

        if not fixtures:
            st.warning("Nie znaleziono meczów dla tej ligi i sezonu.")
        else:
            rows = []

            for match in fixtures:
                rows.append({
                    "Data": match["fixture"]["date"],
                    "Gospodarze": match["teams"]["home"]["name"],
                    "Goście": match["teams"]["away"]["name"],
                    "Wynik": (
                        f'{match["goals"]["home"]} : '
                        f'{match["goals"]["away"]}'
                        if match["goals"]["home"] is not None
                        else "-"
                    ),
                    "Status": match["fixture"]["status"]["long"]
                })

            df = pd.DataFrame(rows)
            df["Data"] = pd.to_datetime(
                df["Data"], utc=True
            ).dt.tz_convert("Europe/Warsaw").dt.strftime(
                "%d.%m.%Y %H:%M"
            )

            st.success(f"Znaleziono {len(df)} meczów!")
            st.dataframe(df, use_container_width=True)

    except KeyError:
        st.error("Brakuje klucza API. Sprawdź ustawienia Secrets w Streamlit.")
    except requests.exceptions.RequestException as e:
        st.error(f"Błąd połączenia z API: {e}")
    except Exception as e:
        st.error(f"Wystąpił błąd: {e}")

st.caption("Football AI — prognozy i analiza meczów. Wyniki nie gwarantują wygranej.")




