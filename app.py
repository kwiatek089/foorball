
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
st.subheader("Terminarz i analiza nadchodzących spotkań")

LEAGUES = {
    "Premier League 🇬🇧": 39,
    "La Liga 🇪🇸": 140,
    "Serie A 🇮🇹": 135,
    "Bundesliga 🇩🇪": 78,
    "Ligue 1 🇫🇷": 61,
    "Ekstraklasa 🇵🇱": 106
}

API_URL = "https://v3.football.api-sports.io"
WARSAW = ZoneInfo("Europe/Warsaw")


def get_headers():
    return {
        "x-apisports-key": st.secrets["API_FOOTBALL_KEY"]
    }


@st.cache_data(ttl=21600)
def get_upcoming_matches():

    headers = get_headers()
    today = datetime.now(WARSAW).date()
    now = datetime.now(WARSAW)

    matches_by_id = {}

    for day_number in range(15):

        match_date = today + timedelta(days=day_number)

        params = {
            "date": match_date.isoformat(),
            "timezone": "Europe/Warsaw"
        }

        response = requests.get(
            f"{API_URL}/fixtures",
            headers=headers,
            params=params,
            timeout=30
        )

        response.raise_for_status()
        data = response.json()

        if data.get("errors"):
            raise Exception(str(data["errors"]))

        for match in data.get("response", []):

            fixture = match.get("fixture", {})
            league = match.get("league", {})

            kickoff = datetime.fromisoformat(
                fixture["date"].replace("Z", "+00:00")
            ).astimezone(WARSAW)

            if (
                league.get("id") in list(LEAGUES.values())
                and fixture.get("status", {}).get("short") == "NS"
                and kickoff > now
            ):
                matches_by_id[fixture["id"]] = match

    return sorted(
        matches_by_id.values(),
        key=lambda m: m["fixture"]["date"]
    )


@st.cache_data(ttl=3600)
def get_prediction(fixture_id):

    response = requests.get(
        f"{API_URL}/predictions",
        headers=get_headers(),
        params={"fixture": fixture_id},
        timeout=30
    )

    response.raise_for_status()
    data = response.json()

    if data.get("errors"):
        raise Exception(str(data["errors"]))

    results = data.get("response", [])

    if not results:
        raise Exception(
            "API nie zwróciło prognozy dla tego spotkania."
        )

    return results[0]


def show_percentage(label, value):

    if value is None:
        st.metric(label, "Brak danych")
        return

    try:
        number = float(str(value).replace("%", "").strip())
        st.metric(label, f"{number:g}%")
    except (ValueError, TypeError):
        st.metric(label, str(value))


def show_prediction(prediction):

    predictions = prediction.get("predictions", {})
    percent = predictions.get("percent", {})
    winner = predictions.get("winner") or {}
    goals = predictions.get("goals", {})

    st.divider()
    st.header("📊 Prognoza meczu")

    col1, col2, col3 = st.columns(3)

    with col1:
        show_percentage("1 – Gospodarze", percent.get("home"))

    with col2:
        show_percentage("X – Remis", percent.get("draw"))

    with col3:
        show_percentage("2 – Goście", percent.get("away"))

    st.subheader("⚽ Dodatkowe przewidywania")

    col1, col2 = st.columns(2)

    with col1:
        st.write("**Zwycięzca według API**")

        winner_name = winner.get("name")

        if winner_name:
            st.success(winner_name)
        else:
            st.info("Brak wskazanego faworyta")

        st.write("**Przewidywane gole gospodarzy**")
        st.write(goals.get("home") or "Brak danych")

    with col2:
        st.write("**Over / Under**")

        under_over = predictions.get("under_over")

        if under_over:
            st.info(str(under_over))
        else:
            st.write("Brak danych")

        st.write("**Przewidywane gole gości**")
        st.write(goals.get("away") or "Brak danych")

    advice = predictions.get("advice")

    st.subheader("💡 Wskazówka API")

    if advice:
        st.info(advice)
    else:
        st.write("API nie udostępniło wskazówki.")

    st.caption(
        "Prognoza pochodzi z API-Football. "
        "Nie jest gwarancją wyniku ani rekomendacją zakładu."
    )


# WYBÓR LIGI

league_choice = st.selectbox(
    "Wybierz ligę:",
    ["Wszystkie ligi"] + list(LEAGUES.keys())
)

# POBIERANIE TERMINARZA

if st.button(
    "🔄 POBIERZ NADCHODZĄCE MECZE",
    use_container_width=True
):

    try:
        with st.spinner("Pobieram terminarz..."):
            matches = get_upcoming_matches()

        st.session_state["matches"] = matches

    except Exception as error:
        st.error(f"Błąd pobierania terminarza: {error}")


# WYŚWIETLANIE MECZÓW

matches = st.session_state.get("matches", [])

if matches:

    if league_choice != "Wszystkie ligi":
        selected_league_id = LEAGUES[league_choice]

        matches = [
            match for match in matches
            if match["league"]["id"] == selected_league_id
        ]

    if not matches:
        st.warning("Brak spotkań w wybranej lidze.")

    else:

        st.success(
            f"Znaleziono {len(matches)} nadchodzących spotkań."
        )

        rows = []

        for match in matches:

            fixture = match["fixture"]
            teams = match["teams"]
            league = match["league"]

            kickoff = datetime.fromisoformat(
                fixture["date"].replace("Z", "+00:00")
            ).astimezone(WARSAW)

            rows.append({
                "Data": kickoff.strftime("%d.%m.%Y %H:%M"),
                "Liga": league["name"],
                "Mecz": (
                    teams["home"]["name"]
                    + " - "
                    + teams["away"]["name"]
                )
            })

        st.dataframe(
            pd.DataFrame(rows),
            use_container_width=True,
            hide_index=True
        )

        # WYBÓR MECZU

        st.divider()
        st.header("🔍 Wybierz mecz do analizy")

        match_options = {}

        for match in matches:

            fixture = match["fixture"]
            teams = match["teams"]

            kickoff = datetime.fromisoformat(
                fixture["date"].replace("Z", "+00:00")
            ).astimezone(WARSAW)

            label = (
                kickoff.strftime("%d.%m %H:%M")
                + " | "
                + teams["home"]["name"]
                + " - "
                + teams["away"]["name"]
                + " | "
                + match["league"]["name"]
            )

            match_options[label] = fixture["id"]

        selected_match = st.selectbox(
            "Wskaż spotkanie:",
            list(match_options.keys())
        )

        if st.button(
            "🧠 ANALIZUJ WYBRANY MECZ",
            use_container_width=True
        ):

            try:

                fixture_id = match_options[selected_match]

                with st.spinner("Analizuję spotkanie..."):

                    prediction = get_prediction(fixture_id)

                st.session_state["last_prediction"] = prediction
                st.session_state["last_prediction_id"] = fixture_id

            except Exception as error:

                st.error(
                    "Nie udało się pobrać prognozy. "
                    "Możliwy limit darmowego API lub brak danych. "
                    f"Szczegóły: {error}"
                )

        if (
            st.session_state.get("last_prediction")
            and st.session_state.get("last_prediction_id")
            == match_options[selected_match]
        ):
            show_prediction(
                st.session_state["last_prediction"]
            )

else:

    st.info(
        "Kliknij przycisk POBIERZ NADCHODZĄCE MECZE, "
        "aby rozpocząć."
    )


st.divider()

st.caption(
    "FOOTBALL AI | Analiza piłkarska"
)

st.caption(
    "Prognozy są szacunkowe. Nie gwarantują wygranej."
)
