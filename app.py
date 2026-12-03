
import streamlit as st
import requests
import pandas as pd
import math
from datetime import datetime
from zoneinfo import ZoneInfo
from concurrent.futures import ThreadPoolExecutor
from supabase import create_client

# =========================================================
# KONFIGURACJA
# =========================================================

st.set_page_config(
    page_title="Football AI PRO",
    page_icon="⚽",
    layout="wide",
    initial_sidebar_state="expanded"
)

WARSAW = ZoneInfo("Europe/Warsaw")
UTC = ZoneInfo("UTC")

API_URL = "https://api.api-ninjas.com/v1/soccermatches"
PAGE_SIZE = 20

LEAGUES = {
    "Premier League": "epl",
    "La Liga": "laliga",
    "Bundesliga": "bundesliga",
    "Serie A": "seriea",
    "Ligue 1": "ligue1",
    "Champions League": "ucl",
    "Europa League": "uel",
    "MLS": "mls"
}

PAGES = [
    "📅 TERMINARZ",
    "🧠 ANALIZA MECZU",
    "📚 HISTORIA"
]

# =========================================================
# WYGLĄD PREMIUM
# =========================================================

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700;800&display=swap');

html, body, [class*="css"] {
    font-family: 'DM Sans', sans-serif;
}
.stApp {
    background: #0b1014;
    color: #f1f5f2;
}
section[data-testid="stSidebar"] {
    background: #11191e;
    border-right: 1px solid #26332e;
}
h1, h2, h3 {
    color: #f5faf7 !important;
    font-weight: 800 !important;
}
div[data-testid="stMetric"] {
    background: #151f1d;
    border: 1px solid #293a33;
    border-radius: 14px;
    padding: 15px;
}
div[data-testid="stMetricValue"] {
    color: #4be39a;
    font-weight: 800;
}
div[data-testid="stMetricLabel"] {
    color: #a4b2aa;
}
.stButton button {
    background: #31c985;
    color: #07140d;
    border: none;
    border-radius: 11px;
    font-weight: 800;
    min-height: 43px;
}
.stButton button:hover {
    background: #4be39a;
    color: #07140d;
}
div[data-testid="stTextInput"] input,
div[data-testid="stSelectbox"] div[data-baseweb="select"] {
    background: #151f1d;
    border-radius: 10px;
}
.hero {
    background: linear-gradient(120deg, #142a21, #17201f 65%, #101719);
    border: 1px solid #2c493a;
    border-radius: 20px;
    padding: 27px;
    margin: 5px 0 25px 0;
}
.hero-small {
    color: #55e5a1;
    letter-spacing: 4px;
    font-size: 11px;
    font-weight: 800;
}
.hero-title {
    font-size: 35px;
    font-weight: 900;
    letter-spacing: -1px;
    margin-top: 5px;
}
.hero-desc {
    color: #a6b9ad;
    font-size: 13px;
    margin-top: 5px;
}
.match-vs {
    text-align: center;
    color: #4be39a;
    font-weight: 900;
    font-size: 19px;
}
.prediction-box {
    background: linear-gradient(130deg, #142c21, #17221e);
    border: 1px solid #34734f;
    border-radius: 18px;
    padding: 25px;
    text-align: center;
    margin: 15px 0;
}
.prediction-number {
    font-size: 62px;
    color: #4be39a;
    font-weight: 900;
}
.prediction-label {
    color: #9eb6a6;
    font-size: 11px;
    letter-spacing: 3px;
}
.score-card {
    background: #151f1d;
    border: 1px solid #30443a;
    border-radius: 12px;
    padding: 13px 5px;
    text-align: center;
}
.score-value {
    font-size: 21px;
    font-weight: 900;
}
.score-prob {
    color: #4be39a;
    font-size: 12px;
}
.form-pill {
    display: inline-block;
    padding: 6px 10px;
    margin: 3px;
    border-radius: 7px;
    font-weight: 900;
    font-size: 12px;
}
.form-W { background: #16452e; color: #55e5a1; }
.form-D { background: #4a3c18; color: #f4d36a; }
.form-L { background: #4a2027; color: #ff8290; }
hr { border-color: #293630; }
footer { visibility: hidden; }

@media(max-width:600px) {
    .hero-title { font-size: 27px; }
    .hero { padding: 19px; }
}
</style>
""", unsafe_allow_html=True)

st.markdown("""
<div class="hero">
    <div class="hero-small">FOOTBALL INTELLIGENCE</div>
    <div class="hero-title">FOOTBALL <span style="color:#4be39a">AI PRO</span></div>
    <div class="hero-desc">
        Analiza meczów • Advanced Score Prediction • Historia prognoz
    </div>
</div>
""", unsafe_allow_html=True)

# =========================================================
# SECRETS I SUPABASE
# =========================================================

def get_secret(name):
    try:
        return str(st.secrets[name]).strip().strip('"').strip("'")
    except Exception:
        return ""


@st.cache_resource
def get_supabase():
    try:
        url = get_secret("SUPABASE_URL").rstrip("/")
        key = get_secret("SUPABASE_KEY")

        if url.endswith("/rest/v1"):
            url = url[:-8].rstrip("/")

        if not url.startswith("https://") or ".supabase.co" not in url:
            raise ValueError("Nieprawidłowy SUPABASE_URL.")

        if not key:
            raise ValueError("Brak SUPABASE_KEY.")

        return create_client(url, key)

    except Exception as error:
        st.error(f"Błąd Supabase: {error}")
        return None


def save_prediction(data):
    db = get_supabase()

    if db is None:
        return False

    try:
        db.table("predictions").insert(data).execute()
        load_history.clear()
        return True
    except Exception as error:
        st.error(f"Błąd zapisu prognozy: {error}")
        return False


@st.cache_data(ttl=60, show_spinner=False)
def load_history():
    db = get_supabase()

    if db is None:
        return {"error": "Brak połączenia z Supabase."}

    try:
        result = (
            db.table("predictions")
            .select("*")
            .order("created_at", desc=True)
            .limit(200)
            .execute()
        )
        return result.data or []

    except Exception as error:
        return {"error": str(error)}


# =========================================================
# API NINJAS
# =========================================================

@st.cache_data(ttl=1800, show_spinner=False)
def get_league_matches(league, api_key, season):

    headers = {"X-Api-Key": api_key}
    matches = []

    for offset in range(0, 250, 50):

        response = requests.get(
            API_URL,
            headers=headers,
            params={
                "league": league,
                "season": season,
                "offset": offset
            },
            timeout=(5, 15)
        )

        if response.status_code == 401:
            raise Exception("Nieprawidłowy klucz API.")

        if response.status_code == 403:
            raise Exception("Brak dostępu do ligi.")

        if response.status_code == 429:
            raise Exception("Przekroczono limit API.")

        response.raise_for_status()
        result = response.json()

        if isinstance(result, dict):
            if result.get("success") is False:
                raise Exception(str(result.get("message", result)))

            result = result.get("data", [])

        if not isinstance(result, list) or not result:
            break

        matches.extend(result)

        if len(result) < 50:
            break

    return matches


def load_one_league(item, api_key, season):

    league_name, league_code = item

    try:
        matches = get_league_matches(
            league_code,
            api_key,
            season
        )

        for match in matches:
            match["league_name"] = league_name

        return league_name, matches, None

    except Exception as error:
        return league_name, [], str(error)


@st.cache_data(ttl=1800, show_spinner=False)
def load_all_matches(api_key, season):

    all_matches = []
    errors = {}

    with ThreadPoolExecutor(max_workers=8) as executor:

        results = list(executor.map(
            lambda item: load_one_league(
                item, api_key, season
            ),
            LEAGUES.items()
        ))

    unique = {}

    for league_name, matches, error in results:

        if error:
            errors[league_name] = error
            continue

        for match in matches:

            match_id = (
                match.get("game_id")
                or match.get("id")
            )

            if not match_id:
                home, away = get_match_teams(match)

                date_value = (
                    match.get("date")
                    or match.get("datetime")
                    or match.get("start_time")
                    or ""
                )

                match_id = (
                    f"{league_name}_{home}_{away}_{date_value}"
                )

            match["league_name"] = league_name
            unique[str(match_id)] = match

    return list(unique.values()), errors


# =========================================================
# OBSŁUGA DANYCH MECZU
# =========================================================

def get_team_name(team):

    if isinstance(team, dict):
        return (
            team.get("name")
            or team.get("team_name")
            or "Nieznana drużyna"
        )

    return str(team or "Nieznana drużyna")


def get_match_teams(match):

    home = match.get("home_team") or match.get("homeTeam") or {}
    away = match.get("away_team") or match.get("awayTeam") or {}

    return get_team_name(home), get_team_name(away)


def get_team_id(team):

    if isinstance(team, dict):
        return str(
            team.get("team_id")
            or team.get("id")
            or ""
        )

    return str(team or "")


def get_match_id(match):
    return str(match.get("game_id") or match.get("id") or "")


def get_match_date(match):

    value = (
        match.get("start_time")
        or match.get("datetime")
        or match.get("date")
        or match.get("utcDate")
    )

    if not value:
        return None

    try:
        parsed = datetime.fromisoformat(
            str(value).replace("Z", "+00:00")
        )

        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=UTC)

        return parsed.astimezone(WARSAW)

    except Exception:

        try:
            parsed = datetime.strptime(
                str(value)[:10],
                "%Y-%m-%d"
            )

            return parsed.replace(tzinfo=WARSAW)

        except Exception:
            return None


def get_status(match):
    return str(match.get("status", "")).lower().strip()


def is_finished(match):

    return get_status(match) in [
        "final",
        "finished",
        "ft",
        "aet",
        "pen"
    ]


def get_score(match):

    home = match.get("home_score")
    away = match.get("away_score")

    if home is None or away is None:

        score = match.get("score")

        if isinstance(score, dict):
            home = score.get("home")
            away = score.get("away")

        elif isinstance(score, str) and "-" in score:

            try:
                parts = score.replace(" ", "").split("-")
                home = int(parts[0])
                away = int(parts[1])

            except Exception:
                return None, None

    try:
        if home is None or away is None:
            return None, None

        return int(home), int(away)

    except Exception:
        return None, None


# =========================================================
# INTELIGENTNY INDEKS FORMY
# =========================================================

LEAGUE_HOME_AVG = 1.45
LEAGUE_AWAY_AVG = 1.15
FORM_PRIOR = 1.30


def build_form_index(matches):

    index = {}

    for match in matches:

        if not is_finished(match):
            continue

        home_obj = match.get("home_team") or match.get("homeTeam") or {}
        away_obj = match.get("away_team") or match.get("awayTeam") or {}

        home, away = get_match_teams(match)

        home_id = get_team_id(home_obj)
        away_id = get_team_id(away_obj)

        goals_home, goals_away = get_score(match)

        if goals_home is None or goals_away is None:
            continue

        match_date = get_match_date(match)

        if match_date is None:
            continue

        if goals_home > goals_away:
            home_result, away_result = "W", "L"
        elif goals_home == goals_away:
            home_result, away_result = "D", "D"
        else:
            home_result, away_result = "L", "W"

        home_record = {
            "date": match_date,
            "scored": goals_home,
            "conceded": goals_away,
            "result": home_result,
            "venue": "home"
        }

        away_record = {
            "date": match_date,
            "scored": goals_away,
            "conceded": goals_home,
            "result": away_result,
            "venue": "away"
        }

        for key in [home_id, "name:" + home.lower()]:

            if key:
                index.setdefault(key, []).append(home_record)

        for key in [away_id, "name:" + away.lower()]:

            if key:
                index.setdefault(key, []).append(away_record)

    for key in index:

        index[key].sort(
            key=lambda x: x["date"],
            reverse=True
        )

    return index


def team_form(team_id, team_name, form_index, before_date=None):

    records = form_index.get(team_id, []) if team_id else []

    if not records:
        records = form_index.get(
            "name:" + team_name.lower(),
            []
        )

    if before_date is None:
        records = []
    else:
        records = [
            x for x in records
            if x["date"] < before_date
        ]

    records = records[:10]

    if not records:

        return {
            "scored": FORM_PRIOR,
            "conceded": FORM_PRIOR,
            "count": 0,
            "results": [],
            "home_records": [],
            "away_records": []
        }

    weights = [
        1.00, 0.92, 0.84, 0.76, 0.68,
        0.60, 0.52, 0.44, 0.36, 0.28
    ][:len(records)]

    weight_sum = sum(weights)

    scored_avg = sum(
        x["scored"] * w
        for x, w in zip(records, weights)
    ) / weight_sum

    conceded_avg = sum(
        x["conceded"] * w
        for x, w in zip(records, weights)
    ) / weight_sum

    reliability = min(len(records) / 8, 1.0)

    scored = (
        scored_avg * reliability
        + FORM_PRIOR * (1 - reliability)
    )

    conceded = (
        conceded_avg * reliability
        + FORM_PRIOR * (1 - reliability)
    )

    home_records = [
        x for x in records if x["venue"] == "home"
    ][:5]

    away_records = [
        x for x in records if x["venue"] == "away"
    ][:5]

    return {
        "scored": scored,
        "conceded": conceded,
        "count": len(records),
        "results": records[:5],
        "home_records": home_records,
        "away_records": away_records
    }


def prepare_match(match, form_index):

    home_obj = match.get("home_team") or match.get("homeTeam") or {}
    away_obj = match.get("away_team") or match.get("awayTeam") or {}

    home, away = get_match_teams(match)

    home_id = get_team_id(home_obj)
    away_id = get_team_id(away_obj)

    match_date = get_match_date(match)

    home_form = team_form(
        home_id,
        home,
        form_index,
        match_date
    )

    away_form = team_form(
        away_id,
        away,
        form_index,
        match_date
    )

    match_id = get_match_id(match)

    if not match_id:
        match_id = (
            str(match.get("league_name", ""))
            + "_" + home + "_" + away + "_"
            + str(match.get("date") or match.get("datetime") or "")
        )

    return {
        "id": match_id,
        "league": match.get("league_name") or match.get("league", ""),
        "home": home,
        "away": away,
        "home_id": home_id,
        "away_id": away_id,

        "date": (
            match_date.strftime("%d.%m.%Y %H:%M")
            if match_date else "Brak daty"
        ),

        "match_date": (
            match_date.isoformat()
            if match_date else ""
        ),

        "status": get_status(match),

        "home_scored": home_form["scored"],
        "home_conceded": home_form["conceded"],
        "away_scored": away_form["scored"],
        "away_conceded": away_form["conceded"],

        "home_games": home_form["count"],
        "away_games": away_form["count"],

        "home_results": home_form["results"],
        "away_results": away_form["results"],

        "home_home_records": home_form["home_records"],
        "away_away_records": away_form["away_records"],

        "original": match
    }


@st.cache_data(ttl=1800, show_spinner=False)
def prepare_all_matches(matches):

    form_index = build_form_index(matches)
    prepared = []

    for match in matches:

        try:
            prepared.append(
                prepare_match(match, form_index)
            )

        except Exception:
            continue

    return prepared


# =========================================================
# KONIEC CZĘŚCI 1
# CZĘŚĆ 2 WKLEJ BEZPOŚREDNIO POD TYM KODEM
# =========================================================

# =========================================================
# ADVANCED POISSON ENGINE
# =========================================================

def poisson_probability(goals, expected):

    if expected <= 0:
        return 1.0 if goals == 0 else 0.0

    return (
        math.exp(-expected)
        * expected ** goals
        / math.factorial(goals)
    )


def percentage(value):
    return round(value * 100, 1)


def weighted_venue_average(records, field, fallback):

    if not records:
        return fallback

    weights = [
        1.00, 0.85, 0.70, 0.55, 0.40
    ][:len(records)]

    denominator = sum(weights)

    return sum(
        record[field] * weight
        for record, weight in zip(records, weights)
    ) / denominator


def calculate_model(
    home_scored,
    home_conceded,
    away_scored,
    away_conceded,
    home_games=0,
    away_games=0,
    home_home_records=None,
    away_away_records=None
):

    home_home_records = home_home_records or []
    away_away_records = away_away_records or []

    # -----------------------------------------------------
    # OGÓLNA FORMA
    # -----------------------------------------------------

    home_attack = home_scored / FORM_PRIOR
    home_defense = home_conceded / FORM_PRIOR

    away_attack = away_scored / FORM_PRIOR
    away_defense = away_conceded / FORM_PRIOR

    # -----------------------------------------------------
    # FORMA NA WŁASNYM BOISKU I NA WYJEŹDZIE
    # -----------------------------------------------------

    home_venue_scored = weighted_venue_average(
        home_home_records,
        "scored",
        home_scored
    )

    home_venue_conceded = weighted_venue_average(
        home_home_records,
        "conceded",
        home_conceded
    )

    away_venue_scored = weighted_venue_average(
        away_away_records,
        "scored",
        away_scored
    )

    away_venue_conceded = weighted_venue_average(
        away_away_records,
        "conceded",
        away_conceded
    )

    # Przy małej liczbie meczów domowych/wyjazdowych
    # nie pozwalamy, aby pojedynczy wynik mocno zmieniał prognozę.

    home_venue_reliability = min(
        len(home_home_records) / 4,
        1.0
    )

    away_venue_reliability = min(
        len(away_away_records) / 4,
        1.0
    )

    home_attack = (
        home_attack * (1 - home_venue_reliability)
        + (home_venue_scored / FORM_PRIOR)
        * home_venue_reliability
    )

    home_defense = (
        home_defense * (1 - home_venue_reliability)
        + (home_venue_conceded / FORM_PRIOR)
        * home_venue_reliability
    )

    away_attack = (
        away_attack * (1 - away_venue_reliability)
        + (away_venue_scored / FORM_PRIOR)
        * away_venue_reliability
    )

    away_defense = (
        away_defense * (1 - away_venue_reliability)
        + (away_venue_conceded / FORM_PRIOR)
        * away_venue_reliability
    )

    # -----------------------------------------------------
    # OCZEKIWANA LICZBA GOLI
    # -----------------------------------------------------

    expected_home = (
        LEAGUE_HOME_AVG
        * home_attack
        * away_defense
    )

    expected_away = (
        LEAGUE_AWAY_AVG
        * away_attack
        * home_defense
    )

    expected_home = max(
        0.15,
        min(expected_home, 4.5)
    )

    expected_away = max(
        0.15,
        min(expected_away, 4.5)
    )

    # -----------------------------------------------------
    # MACIERZ WYNIKÓW
    # -----------------------------------------------------

    scores = []
    total_probability = 0.0

    for home_goals in range(11):

        for away_goals in range(11):

            probability = (
                poisson_probability(
                    home_goals,
                    expected_home
                )
                *
                poisson_probability(
                    away_goals,
                    expected_away
                )
            )

            scores.append((
                home_goals,
                away_goals,
                probability
            ))

            total_probability += probability

    # Normalizacja.
    # Dzięki temu prawdopodobieństwa wyników sumują się do 100%.

    if total_probability > 0:

        scores = [
            (h, a, probability / total_probability)
            for h, a, probability in scores
        ]

    # -----------------------------------------------------
    # PRAWDOPODOBIEŃSTWA 1X2 I RYNKÓW
    # -----------------------------------------------------

    home_win = 0.0
    draw = 0.0
    away_win = 0.0

    btts = 0.0

    over_15 = 0.0
    over_25 = 0.0
    over_35 = 0.0

    for h, a, probability in scores:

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

    # -----------------------------------------------------
    # NAJBARDZIEJ PRAWDOPODOBNE WYNIKI
    # -----------------------------------------------------

    scores.sort(
        key=lambda item: item[2],
        reverse=True
    )

    top_scores = scores[:5]

    best_score = top_scores[0]

    # -----------------------------------------------------
    # JAKOŚĆ DANYCH
    # -----------------------------------------------------

    available_games = min(
        home_games,
        away_games
    )

    if available_games >= 8:
        data_quality = "WYSOKA"

    elif available_games >= 5:
        data_quality = "ŚREDNIA"

    elif available_games >= 3:
        data_quality = "NISKA"

    else:
        data_quality = "BARDZO NISKA"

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

        "scores": top_scores,

        "best_score": (
            f"{best_score[0]}:{best_score[1]}"
        ),

        "best_score_probability": best_score[2],

        "data_quality": data_quality,
        "available_games": available_games
    }


# =========================================================
# WYŚWIETLANIE FORMY
# =========================================================

def show_form(results):

    if not results:
        st.caption("Brak wystarczających danych.")
        return

    html = ""

    for item in results:

        result = item["result"]

        html += (
            f'<span class="form-pill form-{result}">'
            f'{result}</span>'
        )

    st.markdown(
        html,
        unsafe_allow_html=True
    )


# =========================================================
# ANALIZA MECZU
# =========================================================

def show_analysis(match):

    model = calculate_model(
        match["home_scored"],
        match["home_conceded"],
        match["away_scored"],
        match["away_conceded"],
        match["home_games"],
        match["away_games"],
        match.get("home_home_records", []),
        match.get("away_away_records", [])
    )

    st.markdown(f"""
    <div class="match-card">
        <div style="display:flex;justify-content:space-around;align-items:center;">
            <div style="text-align:center;flex:1;font-size:20px;font-weight:900;">
                {match['home']}
            </div>
            <div class="match-vs">VS</div>
            <div style="text-align:center;flex:1;font-size:20px;font-weight:900;">
                {match['away']}
            </div>
        </div>
        <div style="text-align:center;margin-top:12px;color:#9caaa2;font-size:12px;">
            {match['league']} • {match['date']}
        </div>
    </div>
    """, unsafe_allow_html=True)

    if match["home_games"] < 5 or match["away_games"] < 5:

        st.warning(
            "Jedna z drużyn ma mniej niż 5 dostępnych "
            "ostatnich meczów. Prognoza ma ograniczoną "
            "podstawę statystyczną."
        )

    # -----------------------------------------------------
    # GŁÓWNA PROGNOZA
    # -----------------------------------------------------

    st.markdown("### 🎯 NAJBARDZIEJ PRAWDOPODOBNY WYNIK")

    c1, c2, c3 = st.columns(3)

    c1.metric(
        "DOKŁADNY WYNIK",
        model["best_score"]
    )

    c2.metric(
        "PRAWDOPODOBIEŃSTWO",
        f"{percentage(model['best_score_probability'])}%"
    )

    c3.metric(
        "JAKOŚĆ DANYCH",
        model["data_quality"]
    )

    st.markdown(f"""
    <div class="prediction-box">
        <div class="prediction-label">
            GŁÓWNA PROGNOZA FOOTBALL AI PRO
        </div>
        <div class="prediction-number">
            {model['best_score']}
        </div>
        <div style="font-weight:800;">
            Prawdopodobieństwo:
            {percentage(model['best_score_probability'])}%
        </div>
    </div>
    """, unsafe_allow_html=True)

    st.caption(
        "Procent oznacza szacowane prawdopodobieństwo "
        "wystąpienia dokładnego wyniku, a nie gwarancję."
    )

    c1, c2 = st.columns(2)

    c1.metric(
        "Oczekiwane gole gospodarzy",
        f"{model['home_goals']:.2f}"
    )

    c2.metric(
        "Oczekiwane gole gości",
        f"{model['away_goals']:.2f}"
    )

    # -----------------------------------------------------
    # TOP 5 WYNIKÓW
    # -----------------------------------------------------

    st.divider()

    st.markdown(
        "### ⚽ TOP 5 NAJBARDZIEJ PRAWDOPODOBNYCH WYNIKÓW"
    )

    columns = st.columns(5)

    for index, (h, a, probability) in enumerate(
        model["scores"]
    ):

        with columns[index]:

            st.markdown(f"""
            <div class="score-card">
                <div class="score-value">{h}:{a}</div>
                <div class="score-prob">
                    {percentage(probability)}%
                </div>
            </div>
            """, unsafe_allow_html=True)

    # -----------------------------------------------------
    # FORMA DRUŻYN
    # -----------------------------------------------------

    st.divider()

    st.markdown("### 📊 FORMA DRUŻYN")

    c1, c2 = st.columns(2)

    with c1:

        st.markdown(f"**{match['home']}**")

        show_form(match["home_results"])

        st.metric(
            "Gole strzelone / mecz",
            f"{match['home_scored']:.2f}"
        )

        st.metric(
            "Gole stracone / mecz",
            f"{match['home_conceded']:.2f}"
        )

        st.caption(
            f"Ostatnie mecze: {match['home_games']}"
        )

        if match.get("home_home_records"):

            st.caption(
                "Dostępne mecze na własnym boisku: "
                f"{len(match['home_home_records'])}"
            )

    with c2:

        st.markdown(f"**{match['away']}**")

        show_form(match["away_results"])

        st.metric(
            "Gole strzelone / mecz",
            f"{match['away_scored']:.2f}"
        )

        st.metric(
            "Gole stracone / mecz",
            f"{match['away_conceded']:.2f}"
        )

        st.caption(
            f"Ostatnie mecze: {match['away_games']}"
        )

        if match.get("away_away_records"):

            st.caption(
                "Dostępne mecze wyjazdowe: "
                f"{len(match['away_away_records'])}"
            )

    # -----------------------------------------------------
    # PROGNOZA 1X2
    # -----------------------------------------------------

    st.divider()

    st.markdown("### 🧠 PROGNOZA 1X2")

    c1, c2, c3 = st.columns(3)

    c1.metric(
        "1 — GOSPODARZE",
        f"{percentage(model['home_win'])}%"
    )

    c2.metric(
        "X — REMIS",
        f"{percentage(model['draw'])}%"
    )

    c3.metric(
        "2 — GOŚCIE",
        f"{percentage(model['away_win'])}%"
    )

    st.progress(model["home_win"])
    st.caption("Wygrana gospodarzy")

    st.progress(model["draw"])
    st.caption("Remis")

    st.progress(model["away_win"])
    st.caption("Wygrana gości")

    # -----------------------------------------------------
    # BTTS
    # -----------------------------------------------------

    st.markdown("### ⚽ BTTS")

    c1, c2 = st.columns(2)

    c1.metric(
        "OBIE STRZELĄ — TAK",
        f"{percentage(model['btts'])}%"
    )

    c2.metric(
        "OBIE STRZELĄ — NIE",
        f"{percentage(1 - model['btts'])}%"
    )

    # -----------------------------------------------------
    # OVER / UNDER
    # -----------------------------------------------------

    st.markdown("### 📈 OVER / UNDER")

    table = pd.DataFrame([
        {
            "Rynek": "Over 1.5",
            "Over": f"{percentage(model['over_15'])}%",
            "Under": f"{percentage(1-model['over_15'])}%"
        },
        {
            "Rynek": "Over 2.5",
            "Over": f"{percentage(model['over_25'])}%",
            "Under": f"{percentage(1-model['over_25'])}%"
        },
        {
            "Rynek": "Over 3.5",
            "Over": f"{percentage(model['over_35'])}%",
            "Under": f"{percentage(1-model['over_35'])}%"
        }
    ])

    st.dataframe(
        table,
        use_container_width=True,
        hide_index=True
    )

    return model


# =========================================================
# AUTOMATYCZNE ROZLICZANIE
# =========================================================

def settle_predictions(matches):

    now = datetime.now(WARSAW)

    last_check = st.session_state.get(
        "last_settlement_check"
    )

    if last_check and (
        now - last_check
    ).total_seconds() < 600:
        return

    st.session_state.last_settlement_check = now

    db = get_supabase()

    if db is None:
        return

    finished_matches = {}

    for match in matches:

        if not is_finished(match):
            continue

        fixture_id = get_match_id(match)

        if fixture_id:
            finished_matches[fixture_id] = match

    if not finished_matches:
        return

    try:

        history = load_history()

        if isinstance(history, dict) and history.get("error"):
            return

        updated = False

        for prediction in history:

            if prediction.get("status") == "finished":
                continue

            fixture_id = str(
                prediction.get("fixture_id", "")
            )

            match = finished_matches.get(fixture_id)

            if not match:
                continue

            home_goals, away_goals = get_score(match)

            if home_goals is None:
                continue

            db.table("predictions").update({
                "actual_home_goals": home_goals,
                "actual_away_goals": away_goals,
                "status": "finished"
            }).eq(
                "fixture_id",
                fixture_id
            ).execute()

            updated = True

        if updated:
            load_history.clear()

    except Exception as error:
        st.warning(
            f"Automatyczne rozliczanie: {error}"
        )


# =========================================================
# STAN APLIKACJI
# =========================================================

DEFAULTS = {
    "all_matches": [],
    "selected_match": None,
    "api_errors": {},
    "analysis_saved": False,
    "last_refresh": None,
    "last_settlement_check": None,
    "nav_page": "📅 TERMINARZ",
    "calendar_page": 1
}

for key, value in DEFAULTS.items():

    if key not in st.session_state:
        st.session_state[key] = value


# =========================================================
# CALLBACKI
# =========================================================

def open_analysis(match):

    st.session_state["selected_match"] = match
    st.session_state["analysis_saved"] = False
    st.session_state["nav_page"] = "🧠 ANALIZA MECZU"


def back_to_calendar():

    st.session_state["selected_match"] = None
    st.session_state["nav_page"] = "📅 TERMINARZ"


# =========================================================
# MENU BOCZNE
# =========================================================

with st.sidebar:

    st.markdown("""
    <div style="padding:12px 0 25px 0;">
        <div style="color:#4be39a;font-size:11px;letter-spacing:4px;font-weight:900;">
            FOOTBALL
        </div>
        <div style="font-size:27px;font-weight:900;">
            AI <span style="color:#4be39a;">PRO</span>
        </div>
        <div style="font-size:10px;color:#87968e;letter-spacing:2px;">
            FOOTBALL INTELLIGENCE
        </div>
    </div>
    """, unsafe_allow_html=True)

    page = st.radio(
        "MENU",
        PAGES,
        key="nav_page",
        label_visibility="collapsed"
    )

    st.divider()

    league_filter = st.selectbox(
        "WYBIERZ LIGĘ",
        ["Wszystkie ligi"] + list(LEAGUES.keys())
    )

    if st.button(
        "🔄 ODŚWIEŻ DANE",
        use_container_width=True
    ):

        get_league_matches.clear()
        load_all_matches.clear()
        prepare_all_matches.clear()
        load_history.clear()

        st.session_state.all_matches = []
        st.session_state.api_errors = {}
        st.session_state.last_refresh = None
        st.session_state.last_settlement_check = None
        st.session_state.calendar_page = 1

        st.rerun()

    st.divider()

    st.markdown("**STATUS SYSTEMU**")

    st.markdown(
        '<span style="color:#4be39a;">●</span> Football AI aktywne',
        unsafe_allow_html=True
    )

    st.caption("API: API Ninjas")
    st.caption("Model: Advanced Poisson")
    st.caption("Baza: Supabase")


# =========================================================
# POBIERANIE TERMINARZA
# =========================================================

if not st.session_state.all_matches:

    api_key = get_secret("API_NINJAS_KEY")

    if not api_key:

        st.error(
            "Brak API_NINJAS_KEY w Streamlit Secrets."
        )

    else:

        current_year = datetime.now(WARSAW).year

        with st.spinner("Pobieranie terminarza..."):

            try:

                matches, errors = load_all_matches(
                    api_key,
                    current_year
                )

                prepared = prepare_all_matches(matches)

                st.session_state.all_matches = prepared
                st.session_state.api_errors = errors
                st.session_state.last_refresh = datetime.now(WARSAW)

            except Exception as error:

                st.error(
                    f"Błąd pobierania danych: {error}"
                )


all_matches = st.session_state.all_matches


# =========================================================
# AUTOMATYCZNE ROZLICZANIE
# =========================================================

if all_matches:

    settle_predictions([
        match["original"]
        for match in all_matches
    ])


# =========================================================
# TERMINARZ
# =========================================================

if page == "📅 TERMINARZ":

    st.markdown("## 📅 TERMINARZ SPOTKAŃ")

    st.caption(
        "Wybierz mecz i uruchom analizę statystyczną."
    )

    if not all_matches:

        st.error(
            "Nie udało się pobrać terminarza. "
            "Sprawdź API_NINJAS_KEY w Streamlit Secrets."
        )

    else:

        today = datetime.now(WARSAW).date()

        c1, c2, c3 = st.columns(3)

        with c1:

            date_filter = st.selectbox(
                "DATA",
                [
                    "Wszystkie",
                    "Dzisiaj",
                    "Przyszłe",
                    "Zakończone"
                ],
                key="date_filter"
            )

        with c2:

            league_options = sorted(set(
                m["league"]
                for m in all_matches
                if m["league"]
            ))

            if league_filter == "Wszystkie ligi":

                selected_league = st.selectbox(
                    "LIGA",
                    ["Wszystkie"] + league_options,
                    key="selected_league"
                )

            else:

                selected_league = league_filter

                st.text_input(
                    "LIGA",
                    value=selected_league,
                    disabled=True
                )

        with c3:

            search = st.text_input(
                "SZUKAJ DRUŻYNY",
                placeholder="Np. Arsenal",
                key="team_search"
            )

        # -------------------------------------------------
        # FILTROWANIE
        # -------------------------------------------------

        visible = []

        for match in all_matches:

            match_date = None

            if match["match_date"]:

                try:
                    match_date = datetime.fromisoformat(
                        match["match_date"]
                    )

                except Exception:
                    pass

            finished = is_finished(match["original"])

            if date_filter == "Dzisiaj":

                if not match_date or match_date.date() != today:
                    continue

            elif date_filter == "Przyszłe":

                if finished:
                    continue

                if match_date and match_date.date() < today:
                    continue

            elif date_filter == "Zakończone":

                if not finished:
                    continue

            if selected_league != "Wszystkie":

                if match["league"] != selected_league:
                    continue

            if search:

                search_text = (
                    match["home"] + " " + match["away"]
                ).lower()

                if search.lower() not in search_text:
                    continue

            visible.append(match)

        visible.sort(
            key=lambda x: x["match_date"] or "9999"
        )

        st.metric(
            "Znalezione spotkania",
            len(visible)
        )

        # -------------------------------------------------
        # PAGINACJA
        # -------------------------------------------------

        total_matches = len(visible)

        total_pages = max(
            1,
            math.ceil(total_matches / PAGE_SIZE)
        )

        current_page = st.session_state.calendar_page

        if current_page > total_pages:

            current_page = total_pages
            st.session_state.calendar_page = current_page

        if current_page < 1:

            current_page = 1
            st.session_state.calendar_page = 1

        start_index = (
            current_page - 1
        ) * PAGE_SIZE

        end_index = min(
            start_index + PAGE_SIZE,
            total_matches
        )

        page_matches = visible[
            start_index:end_index
        ]

        if total_matches == 0:

            st.info(
                "Nie znaleziono meczów dla wybranych filtrów."
            )

        else:

            st.caption(
                f"Wyświetlane mecze: {start_index + 1}–"
                f"{end_index} z {total_matches}"
            )

            for index, match in enumerate(page_matches):

                original = match["original"]

                home_score, away_score = get_score(original)

                if is_finished(original):

                    score = (
                        f"{home_score} : {away_score}"
                        if home_score is not None
                        else "Zakończony"
                    )

                    status_label = "ZAKOŃCZONY"

                else:

                    score = "VS"
                    status_label = "NADCHODZĄCY"

                with st.container(border=True):

                    left, center, right = st.columns([3, 1, 3])

                    with left:
                        st.markdown(
                            f"**{match['home']}**"
                        )

                    with center:

                        st.markdown(
                            f"<div class='match-vs'>{score}</div>",
                            unsafe_allow_html=True
                        )

                    with right:

                        st.markdown(
                            f"<div style='text-align:right;font-weight:800;'>"
                            f"{match['away']}</div>",
                            unsafe_allow_html=True
                        )

                    st.caption(
                        f"{match['league']} • "
                        f"{match['date']} • {status_label}"
                    )

                    st.button(
                        "🧠 ANALIZUJ MECZ",
                        key=(
                            f"analyze_{match['id']}_"
                            f"{start_index + index}"
                        ),
                        use_container_width=True,
                        on_click=open_analysis,
                        args=(match,)
                    )

            # -------------------------------------------------
            # STRONY
            # -------------------------------------------------

            st.divider()

            prev_col, page_col, next_col = st.columns([1, 2, 1])

            with prev_col:

                if st.button(
                    "← POPRZEDNIA",
                    disabled=current_page <= 1,
                    use_container_width=True,
                    key="previous_page"
                ):

                    st.session_state.calendar_page -= 1
                    st.rerun()

            with page_col:

                st.markdown(
                    f"<div style='text-align:center;padding:10px;'>"
                    f"Strona <b>{current_page}</b> z "
                    f"<b>{total_pages}</b></div>",
                    unsafe_allow_html=True
                )

            with next_col:

                if st.button(
                    "NASTĘPNA →",
                    disabled=current_page >= total_pages,
                    use_container_width=True,
                    key="next_page"
                ):

                    st.session_state.calendar_page += 1
                    st.rerun()

        if st.session_state.api_errors:

            with st.expander("Informacje o błędach lig"):

                for league, error in st.session_state.api_errors.items():

                    st.warning(
                        f"{league}: {error}"
                    )


# =========================================================
# ANALIZA MECZU
# =========================================================

elif page == "🧠 ANALIZA MECZU":

    st.markdown("## 🧠 ANALIZA MECZU")

    if st.session_state.selected_match is not None:

        st.button(
            "← POWRÓT DO TERMINARZA",
            on_click=back_to_calendar
        )

        match = st.session_state.selected_match

        model = show_analysis(match)

        st.divider()

        st.markdown("### 💾 ZAPIS PROGNOZY")

        if not st.session_state.analysis_saved:

            if st.button(
                "ZAPISZ PROGNOZĘ W HISTORII",
                type="primary",
                use_container_width=True
            ):

                winner = max([
                    ("1", model["home_win"]),
                    ("X", model["draw"]),
                    ("2", model["away_win"])
                ], key=lambda x: x[1])[0]

                data = {
                    "fixture_id": str(match["id"]),
                    "league": match["league"],
                    "match_date": match["match_date"],
                    "home_team": match["home"],
                    "away_team": match["away"],

                    "predicted_home_goals": float(
                        model["home_goals"]
                    ),

                    "predicted_away_goals": float(
                        model["away_goals"]
                    ),

                    "prediction_1x2": winner,

                    "prediction_btts": (
                        "TAK"
                        if model["btts"] >= 0.5
                        else "NIE"
                    ),

                    "prediction_over25": (
                        "TAK"
                        if model["over_25"] >= 0.5
                        else "NIE"
                    ),

                    "status": "pending"
                }

                if save_prediction(data):

                    st.session_state.analysis_saved = True

                    st.success(
                        "Prognoza została zapisana!"
                    )

                    st.rerun()

        else:

            st.success(
                "Ta prognoza została już zapisana."
            )

    else:

        st.info(
            "Wybierz mecz z terminarza."
        )

        st.button(
            "PRZEJDŹ DO TERMINARZA",
            on_click=back_to_calendar
        )


# =========================================================
# HISTORIA PROGNOZ
# =========================================================

elif page == "📚 HISTORIA":

    st.markdown("## 📚 HISTORIA PROGNOZ")

    st.caption(
        "Wszystkie zapisane analizy i ich wyniki."
    )

    if st.button("🔄 ODŚWIEŻ HISTORIĘ"):

        load_history.clear()
        st.rerun()

    history = load_history()

    if isinstance(history, dict) and history.get("error"):

        st.error(
            f"Błąd historii: {history['error']}"
        )

    elif not history:

        st.info(
            "Nie ma jeszcze zapisanych prognoz."
        )

    else:

        total = len(history)

        finished = [
            x for x in history
            if x.get("status") == "finished"
        ]

        pending = total - len(finished)

        correct = 0
        settled_count = 0

        for item in finished:

            home_goals = item.get("actual_home_goals")
            away_goals = item.get("actual_away_goals")

            if home_goals is None or away_goals is None:
                continue

            settled_count += 1

            actual = (
                "1" if home_goals > away_goals
                else "X" if home_goals == away_goals
                else "2"
            )

            if actual == item.get("prediction_1x2"):
                correct += 1

        accuracy = (
            correct / settled_count * 100
            if settled_count else 0
        )

        c1, c2, c3, c4 = st.columns(4)

        c1.metric("WSZYSTKIE", total)
        c2.metric("ZAKOŃCZONE", len(finished))
        c3.metric("OCZEKUJĄCE", pending)

        c4.metric(
            "SKUTECZNOŚĆ 1X2",
            f"{accuracy:.1f}%"
        )

        st.divider()

        rows = []

        for item in history:

            actual_home = item.get("actual_home_goals")
            actual_away = item.get("actual_away_goals")

            actual_score = (
                f"{actual_home}:{actual_away}"
                if actual_home is not None
                and actual_away is not None
                else "-"
            )

            rows.append({
                "Data": item.get("match_date", ""),
                "Liga": item.get("league", ""),

                "Mecz": (
                    f"{item.get('home_team', '')} - "
                    f"{item.get('away_team', '')}"
                ),

                "Prognoza 1X2": item.get(
                    "prediction_1x2", ""
                ),

                "BTTS": item.get(
                    "prediction_btts", ""
                ),

                "Over 2.5": item.get(
                    "prediction_over25", ""
                ),

                "Wynik": actual_score,

                "Status": item.get(
                    "status", ""
                )
            })

        st.dataframe(
            pd.DataFrame(rows),
            use_container_width=True,
            hide_index=True
        )


# =========================================================
# STOPKA
# =========================================================

st.divider()

st.markdown("""
<div style="text-align:center;padding:15px;color:#829188;">
    <div style="font-size:14px;font-weight:900;letter-spacing:3px;">
        FOOTBALL <span style="color:#4be39a;">AI PRO</span>
    </div>
    <div style="font-size:10px;margin-top:7px;">
        API NINJAS • ADVANCED POISSON • SUPABASE
    </div>
    <div style="font-size:10px;margin-top:8px;">
        Prognozy mają charakter informacyjny
        i nie gwarantują wyników.
    </div>
</div>
""", unsafe_allow_html=True)
