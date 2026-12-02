
import streamlit as st
import requests
import pandas as pd
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

st.set_page_config(
    page_title="Football AI",
    page_icon="⚽",
    layout="wide"
)

st.title("⚽ FOOTBALL AI")
st.subheader("Nadchodzące mecze piłkarskie")

LEAGUES = {
    "Premier League 🇬🇧": 39,
    "La Liga 🇪🇸": 140,
    "Serie A 🇮🇹": 135,
    "Bundesliga 🇩🇪": 78,
    "Ligue 1 🇫🇷": 61,
    "Ekstraklasa 🇵🇱": 106
}

ALL_LEAGUE_IDS = list(LEAGUES.values())

@st.cache_data(ttl=21600)
def get_upcoming_matches():

    api_key = st.secrets["API_FOOTBALL_KEY"]

    url = "https://v3.football.api-sports.io/fixtures"

    headers = {
        "x-apisports-key": api_key
    }

    today = datetime.now(
        ZoneInfo("Europe/Warsaw")
    ).date()

    all_matches = []
    errors = []

    for day_number in range(15):

        match_date = today + timedelta(days=day_number)

        params = {
            "date": match_date.isoformat(),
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
            errors.append(str(data["errors"]))
            continue

        matches = data.get("response", [])

        for match in matches:

            league_id = match.get(
                "league", {}
            ).get("id")

            status = match.get(
                "fixture", {}
            ).get("status", {}).get("short")

            if (
                league_id in ALL_LEAGUE_IDS
                and status in ["NS", "TBD"]
            ):
                all_matches.append(match)

    if errors and not all_matches:
        raise Exception("; ".join(errors))

    return all_matches, errors


st.info(
    "Pokazujemy mecze nierozpoczęte z najbliższych 15 dni."
)

league_choice = st.selectbox(
    "Wybierz ligę:",
    ["Wszystkie ligi"] + list(LEAGUES.keys())
)

if st.button(
    "🔎 POKAŻ NADCHODZĄCE MECZE",
    use_container_width=True
):

    try:

        with st.spinner(
            "Sprawdzam terminarze wszystkich lig..."
        ):

            matches, errors = get_upcoming_matches()

        if league_choice != "Wszystkie ligi":

            selected_id = LEAGUES[league_choice]

            matches = [
                m for m in matches
                if m["league"]["id"] == selected_id
            ]

        if not matches:

            st.warning(
                "Nie znaleziono nadchodzących meczów "
                "w wybranym zakresie."
            )

        else:

            rows = []

            for match in matches:

                fixture = match["fixture"]
                teams = match["teams"]
                league = match["league"]

                rows.append({
                    "Data": fixture["date"],
                    "Liga": league["name"],
                    "Gospodarze": teams["home"]["name"],
                    "Goście": teams["away"]["name"],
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

            df = df.sort_values(
                by="Data"
            ).reset_index(drop=True)

            st.success(
                f"Znaleziono {len(df)} nadchodzących meczów!"
            )

            st.dataframe(
                df,
                use_container_width=True,
                hide_index=True
            )

        if errors:
            st.warning(
                "Niektóre daty nie zostały pobrane: "
                + "; ".join(errors)
            )

    except KeyError:
        st.error(
            "Nie znaleziono klucza API_FOOTBALL_KEY w Secrets."
        )

    except requests.exceptions.RequestException as error:
        st.error(f"Błąd połączenia: {error}")

    except Exception as error:
        st.error(f"Błąd API: {error}")

st.divider()

st.caption(
    "Football AI | Terminarze sześciu lig"
)

st.caption(
    "Dane zależą od dostępności terminarzy w API-Football."
)

