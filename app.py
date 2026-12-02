
import streamlit as st
import requests
import pandas as pd
import math
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

# ==========================================
# KONFIGURACJA
# ==========================================

st.set_page_config(
    page_title="Football AI",
    page_icon="⚽",
    layout="wide"
)

API_URL = "https://v3.football.api-sports.io"
WARSAW = ZoneInfo("Europe/Warsaw")

LEAGUES = {
    "Premier League 🇬🇧": 39,
    "La Liga 🇪🇸": 140,
    "Serie A 🇮🇹": 135,
    "Bundesliga 🇩🇪": 78,
    "Ligue 1 🇫🇷": 61,
    "Ekstraklasa 🇵🇱": 106
}

# ==========================================
# WYGLĄD
# ==========================================

st.markdown("""
<style>
.stApp {
    background: #0b1220;
    color: #ffffff;
}
section[data-testid="stSidebar"] {
    background: #111c30;
}
div[data-testid="stMetric"] {
    background: #14243b;
    border: 1px solid #263d5c;
    padding: 16px;
    border-radius: 12px;
}
.stButton button {
    background: #16a36a;
    color: white;
    border-radius: 10px;
    border: none;
    font-weight: bold;
    min-height: 45px;
}
.stButton button:hover {
    background: #118454;
    color: white;
}
h1, h2, h3 {
    color: #ffffff;
}
</style>
""", unsafe_allow_html=True)

st.title("⚽ FOOTBALL AI")
st.caption("INTELIGENTNA ANALIZA MECZÓW | SYSTEM PROGNOZOWANIA")

# ==========================================
# API
# ==========================================

def get_headers():
    return {
        "x-apisports-key": st.secrets["API_FOOTBALL_KEY"]
    }


def api_get(endpoint, params):
    response = requests.get(
        f"{API_URL}/{endpoint}",
        headers=get_headers(),
        params=params,
        timeout=30
    )

    response.raise_for_status()
    data = response.json()

    if data.get("errors"):
        raise Exception(str(data["errors"]))

    return data.get("response", [])


# ==========================================
# TERMINARZ
# ==========================================

@st.cache_data(ttl=300)
def get_upcoming_matches():
    today = datetime.now(WARSAW).date()
    now = datetime.now(WARSAW)

    matches_by_id = {}

    # Dwa dni ze względu na ograniczenia darmowego API
    for day_number in range(2):
        match_date = today + timedelta(days=day_number)

        fixtures = api_get(
            "fixtures",
            {
                "date": match_date.isoformat(),
                "timezone": "Europe/Warsaw"
            }
        )

        for match in fixtures:
            fixture = match.get("fixture", {})
            league = match.get("league", {})

            kickoff = datetime.fromisoformat(
                fixture["date"].replace("Z", "+00:00")
            ).astimezone(WARSAW)

            if (
                league.get("id") in LEAGUES.values()
                and fixture.get("status", {}).get("short") == "NS"
                and kickoff > now
            ):
                matches_by_id[fixture["id"]] = match

    return sorted(
        matches_by_id.values(),
        key=lambda m: m["fixture"]["date"]
    )


@st.cache_data(ttl=1800)
def get_prediction(fixture_id):
    results = api_get(
        "predictions",
        {"fixture": fixture_id}
    )

    if not results:
        raise Exception("API nie zwróciło prognozy.")

    return results[0]


# ==========================================
# FUNKCJE POMOCNICZE
# ==========================================

def to_float(value):
    if value is None:
        return None

    try:
        return float(
            str(value)
            .replace(",", ".")
            .replace("%", "")
            .strip()
        )
    except (ValueError, TypeError):
        return None


def get_nested(data, *keys):
    for key in keys:
        if not isinstance(data, dict):
            return None
        data = data.get(key)

    return data


def percentage(value):
    if value is None:
        return "Brak danych"

    return f"{value * 100:.1f}%"


# ==========================================
# MODEL POISSONA
# ==========================================

def poisson_probability(goals, expected):
    if expected is None or expected < 0:
        return 0.0

    return (
        math.exp(-expected)
        * expected ** goals
        / math.factorial(goals)
    )


def normalize_probabilities(probabilities):
    total = sum(probabilities)

    if total <= 0:
        return None

    return [p / total for p in probabilities]


def calculate_model(home_team, away_team):

    home_scored = to_float(
        get_nested(home_team, "last_5", "goals", "for", "average")
    )

    home_conceded = to_float(
        get_nested(home_team, "last_5", "goals", "against", "average")
    )

    away_scored = to_float(
        get_nested(away_team, "last_5", "goals", "for", "average")
    )

    away_conceded = to_float(
        get_nested(away_team, "last_5", "goals", "against", "average")
    )

    values = [
        home_scored,
        home_conceded,
        away_scored,
        away_conceded
    ]

    if any(v is None or v < 0 for v in values):
        return None

    expected_home = (home_scored + away_conceded) / 2
    expected_away = (away_scored + home_conceded) / 2

    home_probs = normalize_probabilities([
        poisson_probability(i, expected_home)
        for i in range(11)
    ])

    away_probs = normalize_probabilities([
        poisson_probability(i, expected_away)
        for i in range(11)
    ])

    if home_probs is None or away_probs is None:
        return None

    home_win = 0
    draw = 0
    away_win = 0
    btts = 0
    over_15 = 0
    over_25 = 0
    over_35 = 0

    scores = []

    for h in range(11):
        for a in range(11):

            probability = home_probs[h] * away_probs[a]

            if h > a:
                home_win += probability
            elif h == a:
                draw += probability
            else:
                away_win += probability

            if h > 0 and a > 0:
                btts += probability

            if h + a >= 2:
                over_15 += probability

            if h + a >= 3:
                over_25 += probability

            if h + a >= 4:
                over_35 += probability

            scores.append((h, a, probability))

    scores.sort(key=lambda x: x[2], reverse=True)

    # Kontrola sumy prawdopodobieństw 1X2
    total_1x2 = home_win + draw + away_win

    if total_1x2 > 0:
        home_win /= total_1x2
        draw /= total_1x2
        away_win /= total_1x2

    return {
        "home_goals": expected_home,
        "away_goals": expected_away,
        "home_win": home_win,
        "draw": draw,
        "away_win": away_win,
        "btts": btts,
        "over_15": over_15,
        "over_25": over_25,
        "over_35": over_35,
        "scores": scores[:5]
    }


# ==========================================
# ANALIZA MECZU
# ==========================================

def show_analysis(prediction):

    predictions = prediction.get("predictions", {})
    percent = predictions.get("percent", {})
    teams = prediction.get("teams", {})

    home = teams.get("home", {})
    away = teams.get("away", {})

    st.header("📊 ANALIZA SPOTKANIA")

    st.subheader("1. Prognoza API – 1X2")

    c1, c2, c3 = st.columns(3)

    c1.metric(
        "1 – Gospodarze",
        percent.get("home", "Brak danych")
    )

    c2.metric(
        "X – Remis",
        percent.get("draw", "Brak danych")
    )

    c3.metric(
        "2 – Goście",
        percent.get("away", "Brak danych")
    )

    st.divider()

    st.subheader("2. Forma drużyn – ostatnie 5 meczów")

    c1, c2 = st.columns(2)

    with c1:
        st.markdown(f"### 🏠 {home.get('name', 'Gospodarze')}")

        st.metric(
            "Forma",
            get_nested(home, "last_5", "form") or "Brak danych"
        )

        st.write(
            "Atak:",
            get_nested(home, "last_5", "att") or "Brak danych"
        )

        st.write(
            "Obrona:",
            get_nested(home, "last_5", "def") or "Brak danych"
        )

        st.write(
            "Średnia strzelonych goli:",
            get_nested(home, "last_5", "goals", "for", "average")
            or "Brak danych"
        )

        st.write(
            "Średnia straconych goli:",
            get_nested(home, "last_5", "goals", "against", "average")
            or "Brak danych"
        )

    with c2:
        st.markdown(f"### ✈️ {away.get('name', 'Goście')}")

        st.metric(
            "Forma",
            get_nested(away, "last_5", "form") or "Brak danych"
        )

        st.write(
            "Atak:",
            get_nested(away, "last_5", "att") or "Brak danych"
        )

        st.write(
            "Obrona:",
            get_nested(away, "last_5", "def") or "Brak danych"
        )

        st.write(
            "Średnia strzelonych goli:",
            get_nested(away, "last_5", "goals", "for", "average")
            or "Brak danych"
        )

        st.write(
            "Średnia straconych goli:",
            get_nested(away, "last_5", "goals", "against", "average")
            or "Brak danych"
        )

    st.divider()

    st.subheader("3. Własny model Poissona")

    model = calculate_model(home, away)

    if model is None:
        st.warning(
            "Brak kompletnych danych do obliczenia modelu."
        )
    else:

        c1, c2 = st.columns(2)

        c1.metric(
            "Oczekiwane gole gospodarzy",
            f"{model['home_goals']:.2f}"
        )

        c2.metric(
            "Oczekiwane gole gości",
            f"{model['away_goals']:.2f}"
        )

        st.markdown("### 🎯 Prawdopodobieństwo 1X2")

        c1, c2, c3 = st.columns(3)

        c1.metric("1", percentage(model["home_win"]))
        c2.metric("X", percentage(model["draw"]))
        c3.metric("2", percentage(model["away_win"]))

        st.progress(
            min(1.0, max(0.0, model["home_win"]))
        )

        st.caption("Prawdopodobieństwo wygranej gospodarzy")

        st.progress(
            min(1.0, max(0.0, model["draw"]))
        )

        st.caption("Prawdopodobieństwo remisu")

        st.progress(
            min(1.0, max(0.0, model["away_win"]))
        )

        st.caption("Prawdopodobieństwo wygranej gości")

        st.divider()

        st.markdown("### ⚽ BTTS")

        c1, c2 = st.columns(2)

        c1.metric("Obie strzelą – TAK", percentage(model["btts"]))
        c2.metric("Obie strzelą – NIE", percentage(1 - model["btts"]))

        st.markdown("### 📈 Over / Under")

        table = pd.DataFrame([
            {
                "Rynek": "Over 1.5",
                "Over": percentage(model["over_15"]),
                "Under": percentage(1 - model["over_15"])
            },
            {
                "Rynek": "Over 2.5",
                "Over": percentage(model["over_25"]),
                "Under": percentage(1 - model["over_25"])
            },
            {
                "Rynek": "Over 3.5",
                "Over": percentage(model["over_35"]),
                "Under": percentage(1 - model["over_35"])
            }
        ])

        st.dataframe(
            table,
            use_container_width=True,
            hide_index=True
        )

        st.markdown("### 🥅 Najbardziej prawdopodobne wyniki")

        score_rows = []

        for h, a, prob in model["scores"]:
            score_rows.append({
                "Wynik": f"{h}:{a}",
                "Prawdopodobieństwo": percentage(prob)
            })

        st.dataframe(
            pd.DataFrame(score_rows),
            use_container_width=True,
            hide_index=True
        )

        st.caption(
            "Model Poissona wykorzystuje średnie gole z ostatnich "
            "5 spotkań. Nie jest to gwarancja wyniku."
        )

    st.divider()

    st.subheader("4. Wskazówka API")

    advice = predictions.get("advice")

    if advice:
        st.info(advice)
    else:
        st.write("Brak wskazówki API.")

    winner = predictions.get("winner") or {}

    if winner.get("name"):
        st.write("Faworyt API:", winner["name"])

    st.caption(
        "Prognozy są szacunkami statystycznymi. "
        "Nie gwarantują wygranej ani zysku."
    )


# ==========================================
# GŁÓWNA APLIKACJA
# ==========================================

st.sidebar.title("⚽ FOOTBALL AI")

league_choice = st.sidebar.selectbox(
    "Wybierz ligę",
    ["Wszystkie ligi"] + list(LEAGUES.keys())
)

if st.sidebar.button(
    "🔄 ODŚWIEŻ TERMINARZ",
    use_container_width=True
):
    get_upcoming_matches.clear()
    st.session_state.pop("matches", None)
    st.session_state.pop("prediction", None)
    st.rerun()

if st.button(
    "📅 POBIERZ NADCHODZĄCE MECZE",
    use_container_width=True
):

    try:
        with st.spinner("Pobieram terminarz..."):
            st.session_state["matches"] = get_upcoming_matches()

        st.session_state.pop("prediction", None)

    except Exception as error:
        st.error(f"Błąd terminarza: {error}")


matches = st.session_state.get("matches", [])

if matches:

    if league_choice != "Wszystkie ligi":
        league_id = LEAGUES[league_choice]

        matches = [
            m for m in matches
            if m["league"]["id"] == league_id
        ]

    st.subheader("📅 NADCHODZĄCE SPOTKANIA")

    if not matches:
        st.warning("Nie znaleziono nadchodzących spotkań.")
    else:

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

        st.divider()

        st.subheader("🏆 ANALIZA WYBRANEGO MECZU")

        options = {}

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

            options[label] = fixture["id"]

        selected = st.selectbox(
            "Wybierz spotkanie do analizy:",
            list(options.keys())
        )

        if st.button(
            "🧠 ANALIZUJ MECZ",
            use_container_width=True
        ):

            try:
                fixture_id = options[selected]

                with st.spinner("AI analizuje spotkanie..."):
                    result = get_prediction(fixture_id)

                st.session_state["prediction"] = result
                st.session_state["prediction_id"] = fixture_id

            except Exception as error:
                st.error(
                    "Nie udało się pobrać prognozy: "
                    + str(error)
                )

        if (
            st.session_state.get("prediction")
            and st.session_state.get("prediction_id") == options[selected]
        ):
            show_analysis(
                st.session_state["prediction"]
            )

else:
    st.info(
        "Kliknij POBIERZ NADCHODZĄCE MECZE, aby rozpocząć analizę."
    )

st.divider()

st.caption(
    "FOOTBALL AI | Analiza piłkarska | Dane API-Football"
)
