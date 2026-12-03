
import streamlit as st
import requests
import pandas as pd
import math
from datetime import datetime
from zoneinfo import ZoneInfo
from supabase import create_client

# ==========================================
# KONFIGURACJA
# ==========================================

st.set_page_config(
    page_title="Football AI",
    page_icon="⚽",
    layout="wide",
    initial_sidebar_state="expanded"
)

API_URL = "https://api.api-ninjas.com/v1"
WARSAW = ZoneInfo("Europe/Warsaw")
SEASON = 2026

LEAGUES = {
    "Premier League 🇬🇧": "epl",
    "La Liga 🇪🇸": "laliga",
    "Serie A 🇮🇹": "seriea",
    "Bundesliga 🇩🇪": "bundesliga",
    "Ligue 1 🇫🇷": "ligue1"
}

# ==========================================
# WYGLĄD PREMIUM
# ==========================================

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700;800&family=Space+Grotesk:wght@500;600;700&display=swap');

:root {
    --bg: #080d17;
    --panel: #101a2b;
    --line: rgba(148, 163, 184, .15);
    --muted: #91a1b8;
    --text: #f4f7fb;
    --green: #20d890;
}

html, body, [class*="css"] {
    font-family: 'DM Sans', sans-serif;
}

.stApp {
    background:
        radial-gradient(ellipse at 12% 0%, rgba(19, 122, 91, .16), transparent 34%),
        radial-gradient(ellipse at 90% 8%, rgba(34, 91, 145, .13), transparent 30%),
        var(--bg);
    color: var(--text);
}

[data-testid="stHeader"] {
    background: rgba(8, 13, 23, .82);
}

[data-testid="stMain"] .block-container {
    max-width: 1440px;
    padding-top: 2rem;
    padding-bottom: 3rem;
}

section[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #101b2c 0%, #0b1422 100%);
    border-right: 1px solid var(--line);
}

section[data-testid="stSidebar"] > div {
    padding-top: 1.5rem;
}

section[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p {
    color: #b7c5d8;
}

h1, h2, h3, h4 {
    color: var(--text) !important;
    font-family: 'Space Grotesk', sans-serif !important;
    letter-spacing: -.4px;
}

p, label, .stCaption {
    color: #b8c5d7;
}

.hero {
    position: relative;
    overflow: hidden;
    padding: 30px 32px;
    margin: 4px 0 28px 0;
    border: 1px solid rgba(32, 216, 144, .22);
    border-radius: 22px;
    background:
        radial-gradient(circle at 85% 20%, rgba(32, 216, 144, .19), transparent 28%),
        linear-gradient(115deg, #14283a 0%, #102235 55%, #102d2b 100%);
    box-shadow: 0 18px 55px rgba(0, 0, 0, .22);
}

.hero-kicker {
    color: var(--green);
    font-size: 11px;
    font-weight: 800;
    letter-spacing: 2.4px;
    text-transform: uppercase;
    margin-bottom: 10px;
}

.hero-title {
    color: #ffffff;
    font-family: 'Space Grotesk', sans-serif;
    font-size: clamp(29px, 4vw, 43px);
    line-height: 1.08;
    font-weight: 700;
    margin: 0;
}

.hero-subtitle {
    color: #aebed0;
    font-size: 14px;
    margin-top: 12px;
}

.hero-pill {
    display: inline-block;
    margin-top: 17px;
    padding: 7px 12px;
    border: 1px solid rgba(32, 216, 144, .3);
    border-radius: 999px;
    background: rgba(32, 216, 144, .09);
    color: #71edbd;
    font-size: 11px;
    font-weight: 700;
    letter-spacing: .7px;
}

.section-eyebrow {
    color: var(--green);
    font-size: 10px;
    font-weight: 800;
    letter-spacing: 2px;
    text-transform: uppercase;
    margin-bottom: 4px;
}

div[data-testid="stMetric"] {
    background: linear-gradient(145deg, #15243a, #101b2c);
    border: 1px solid var(--line);
    padding: 17px 18px;
    border-radius: 16px;
    box-shadow: 0 8px 24px rgba(0, 0, 0, .12);
}

div[data-testid="stMetric"] label {
    color: #9eafc5 !important;
    font-size: 12px !important;
    font-weight: 600 !important;
}

div[data-testid="stMetric"] [data-testid="stMetricValue"] {
    color: #f7fbff !important;
    font-family: 'Space Grotesk', sans-serif;
    font-weight: 700;
}

.stButton button, .stDownloadButton button {
    background: linear-gradient(135deg, #20c985, #0d9b69);
    color: #04150f !important;
    border: 1px solid rgba(71, 240, 177, .35);
    border-radius: 12px;
    min-height: 45px;
    padding: 8px 18px;
    font-weight: 800;
    letter-spacing: .2px;
    transition: all .18s ease;
    box-shadow: 0 7px 20px rgba(16, 185, 129, .13);
}

.stButton button:hover, .stDownloadButton button:hover {
    background: linear-gradient(135deg, #49e5a5, #16b981);
    border-color: #58efb1;
    color: #03130d !important;
    transform: translateY(-1px);
}

[data-baseweb="select"] > div,
[data-baseweb="input"] > div {
    background: #111e30;
    border-color: #2a3d56;
    border-radius: 11px;
}

[data-baseweb="select"] span,
[data-baseweb="input"] input {
    color: #eef4fb;
}

[data-testid="stDataFrame"] {
    border: 1px solid var(--line);
    border-radius: 14px;
    overflow: hidden;
}

[data-testid="stProgressBar"] > div > div {
    background: linear-gradient(90deg, #0fa66f, #4be6a8);
    border-radius: 20px;
}

hr {
    border-color: var(--line) !important;
}

div[data-testid="stAlert"] {
    border-radius: 12px;
    border: 1px solid var(--line);
}

footer {
    visibility: hidden;
}

@media (max-width: 700px) {
    [data-testid="stMain"] .block-container {
        padding-left: 1rem;
        padding-right: 1rem;
        padding-top: 1rem;
    }

    .hero {
        padding: 23px 20px;
        border-radius: 17px;
    }

    .hero-subtitle {
        font-size: 12px;
    }
}
</style>
""", unsafe_allow_html=True)

st.markdown("""
<div class="hero">
    <div class="hero-kicker">Football intelligence platform</div>
    <div class="hero-title">
        FOOTBALL <span style="color:#20d890">AI</span>
    </div>
    <div class="hero-subtitle">
        Analiza spotkań • Model statystyczny • Centrum prognoz
    </div>
    <div class="hero-pill">
        ● SYSTEM ANALITYCZNY ONLINE
    </div>
</div>
""", unsafe_allow_html=True)


# ==========================================
# SUPABASE
# ==========================================

@st.cache_resource
def get_supabase():
    try:
        return create_client(
            st.secrets["SUPABASE_URL"].rstrip("/"),
            st.secrets["SUPABASE_KEY"]
        )
    except Exception:
        return None


def save_prediction(data):
    db = get_supabase()

    if db is None:
        st.error("Brak połączenia z Supabase.")
        return False

    try:
        db.table("predictions").insert(data).execute()
        return True
    except Exception as error:
        st.error(f"Błąd zapisu: {error}")
        return False


def load_history():
    db = get_supabase()

    if db is None:
        return []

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
        st.error(f"Błąd historii: {error}")
        return []


# ==========================================
# API NINJAS
# ==========================================

def get_api_key():
    try:
        return st.secrets["API_NINJAS_KEY"]
    except Exception:
        return None


@st.cache_data(ttl=900, show_spinner=False)
def get_league_matches(league, season, api_key):
    headers = {"X-Api-Key": api_key}
    matches = []

    for offset in range(0, 1000, 50):
        response = requests.get(
            f"{API_URL}/soccermatches",
            headers=headers,
            params={
                "league": league,
                "season": season,
                "offset": offset
            },
            timeout=25
        )

        if response.status_code == 401:
            raise Exception("Nieprawidłowy klucz API Ninjas.")

        if response.status_code == 403:
            raise Exception("Brak dostępu do tych danych w planie API.")

        if response.status_code == 429:
            raise Exception("Przekroczono limit zapytań API.")

        response.raise_for_status()
        data = response.json()

        if not isinstance(data, list):
            raise Exception("API zwróciło nieprawidłowe dane.")

        matches.extend(data)

        if len(data) < 50:
            break

    return matches


def load_all_matches():
    api_key = get_api_key()

    if not api_key:
        st.error("Brak API_NINJAS_KEY w Secrets.")
        return [], {}

    all_matches = []
    errors = {}

    for league_name, league_code in LEAGUES.items():
        try:
            matches = get_league_matches(
                league_code,
                SEASON,
                api_key
            )

            for match in matches:
                match["league_name"] = league_name

            all_matches.extend(matches)

        except Exception as error:
            errors[league_name] = str(error)

    return all_matches, errors

# ============================================================
# CZĘŚĆ 2/3 — TERMINARZ, FORMA DRUŻYN I ANALIZA POISSONA
# ============================================================

def get_match_datetime(match):
    """Odczytuje datę i godzinę meczu z różnych formatów API."""
    possible_dates = [
        match.get("date"),
        match.get("match_date"),
        match.get("datetime"),
        match.get("fixture", {}).get("date") if isinstance(match.get("fixture"), dict) else None,
    ]

    for value in possible_dates:
        if not value:
            continue

        try:
            parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))

            if parsed.tzinfo is None:
                parsed = parsed.replace(tzinfo=ZoneInfo("UTC"))

            return parsed.astimezone(WARSAW)
        except Exception:
            try:
                parsed = datetime.strptime(str(value)[:10], "%Y-%m-%d")
                return parsed.replace(tzinfo=WARSAW)
            except Exception:
                continue

    return None


def get_team_name(team):
    if isinstance(team, dict):
        return (
            team.get("name")
            or team.get("team_name")
            or team.get("displayName")
            or "Nieznana drużyna"
        )

    return str(team or "Nieznana drużyna")


def get_match_teams(match):
    home = (
        match.get("homeTeam")
        or match.get("home_team")
        or match.get("home")
        or {}
    )

    away = (
        match.get("awayTeam")
        or match.get("away_team")
        or match.get("away")
        or {}
    )

    return get_team_name(home), get_team_name(away)


def get_match_status(match):
    return str(
        match.get("status")
        or match.get("fixture", {}).get("status", {}).get("short", "")
        if isinstance(match.get("fixture"), dict)
        else match.get("status", "")
    ).upper()


def get_match_score(match):
    score = match.get("score")

    if isinstance(score, str) and "-" in score:
        try:
            parts = score.replace(" ", "").split("-")
            return int(parts[0]), int(parts[1])
        except Exception:
            pass

    if isinstance(score, dict):
        home = score.get("home")
        away = score.get("away")

        if home is not None and away is not None:
            return int(home), int(away)

    home_score = match.get("home_score")
    away_score = match.get("away_score")

    if home_score is not None and away_score is not None:
        return int(home_score), int(away_score)

    return None, None


def team_form(team_name, matches, limit=8):
    """Analizuje ostatnie wyniki drużyny."""
    results = []

    for match in matches:
        home, away = get_match_teams(match)

        if team_name.lower() not in (home.lower(), away.lower()):
            continue

        status = get_match_status(match)

        if status not in ["FINISHED", "FT", "AET", "PEN", "MATCH FINISHED"]:
            continue

        home_goals, away_goals = get_match_score(match)

        if home_goals is None or away_goals is None:
            continue

        is_home = home.lower() == team_name.lower()

        scored = home_goals if is_home else away_goals
        conceded = away_goals if is_home else home_goals

        if scored > conceded:
            result = "W"
            points = 3
        elif scored == conceded:
            result = "D"
            points = 1
        else:
            result = "L"
            points = 0

        results.append({
            "result": result,
            "points": points,
            "scored": scored,
            "conceded": conceded,
            "date": get_match_datetime(match)
        })

    results.sort(
        key=lambda x: x["date"] or datetime.min.replace(tzinfo=WARSAW),
        reverse=True
    )

    results = results[:limit]

    if not results:
        return {
            "matches": 0,
            "points": 0,
            "wins": 0,
            "draws": 0,
            "losses": 0,
            "scored": 1.35,
            "conceded": 1.35,
            "average_scored": 1.35,
            "average_conceded": 1.35,
            "form": "BRAK DANYCH",
            "results": []
        }

    wins = sum(1 for x in results if x["result"] == "W")
    draws = sum(1 for x in results if x["result"] == "D")
    losses = sum(1 for x in results if x["result"] == "L")

    scored = sum(x["scored"] for x in results)
    conceded = sum(x["conceded"] for x in results)

    return {
        "matches": len(results),
        "points": sum(x["points"] for x in results),
        "wins": wins,
        "draws": draws,
        "losses": losses,
        "scored": scored,
        "conceded": conceded,
        "average_scored": scored / len(results),
        "average_conceded": conceded / len(results),
        "form": "".join(x["result"] for x in results),
        "results": results
    }


def prepare_match(match, all_matches):
    home, away = get_match_teams(match)

    return {
        "home": home,
        "away": away,
        "date": get_match_datetime(match),
        "status": get_match_status(match),
        "home_form": team_form(home, all_matches),
        "away_form": team_form(away, all_matches),
        "score": get_match_score(match),
        "original": match
    }


# ============================================================
# AUTOMATYCZNE ROZLICZANIE PROGNOZ
# ============================================================

def settle_predictions(matches):
    supabase = get_supabase()

    if supabase is None:
        return

    try:
        history = load_history()

        for prediction in history:
            if prediction.get("settled"):
                continue

            predicted_home = prediction.get("home_team")
            predicted_away = prediction.get("away_team")

            for match in matches:
                home, away = get_match_teams(match)

                if (
                    home.lower() != str(predicted_home).lower()
                    or away.lower() != str(predicted_away).lower()
                ):
                    continue

                status = get_match_status(match)

                if status not in ["FINISHED", "FT", "AET", "PEN", "MATCH FINISHED"]:
                    continue

                home_goals, away_goals = get_match_score(match)

                if home_goals is None or away_goals is None:
                    continue

                predicted_result = prediction.get("prediction", "")
                actual_result = (
                    "1" if home_goals > away_goals
                    else "X" if home_goals == away_goals
                    else "2"
                )

                correct = predicted_result == actual_result

                try:
                    supabase.table("predictions").update({
                        "settled": True,
                        "actual_score": f"{home_goals}-{away_goals}",
                        "correct": correct
                    }).eq("id", prediction.get("id")).execute()
                except Exception:
                    pass

                break

    except Exception:
        pass


# ============================================================
# MODEL MATEMATYCZNY — ROZKŁAD POISSONA
# ============================================================

def poisson_probability(lam, goals):
    try:
        return (
            math.exp(-lam)
            * (lam ** goals)
            / math.factorial(goals)
        )
    except Exception:
        return 0.0


def percentage(value):
    return round(value * 100, 1)


def calculate_model(home_form, away_form):
    """Oblicza prawdopodobieństwa na podstawie formy i goli."""

    home_attack = home_form["average_scored"]
    home_defense = home_form["average_conceded"]

    away_attack = away_form["average_scored"]
    away_defense = away_form["average_conceded"]

    # Średnie ligowe są przybliżeniem, jeśli API nie dostarcza tabeli.
    league_average = 1.35

    home_attack_strength = home_attack / league_average
    away_attack_strength = away_attack / league_average

    home_defense_strength = home_defense / league_average
    away_defense_strength = away_defense / league_average

    expected_home = (
        league_average
        * home_attack_strength
        * away_defense_strength
        * 1.12
    )

    expected_away = (
        league_average
        * away_attack_strength
        * home_defense_strength
        * 0.90
    )

    expected_home = max(0.15, min(expected_home, 4.5))
    expected_away = max(0.15, min(expected_away, 4.5))

    home_win = 0
    draw = 0
    away_win = 0
    over_25 = 0
    under_25 = 0
    btts_yes = 0
    btts_no = 0

    score_probabilities = []

    for home_goals in range(8):
        for away_goals in range(8):
            probability = (
                poisson_probability(expected_home, home_goals)
                * poisson_probability(expected_away, away_goals)
            )

            score_probabilities.append({
                "score": f"{home_goals}-{away_goals}",
                "home_goals": home_goals,
                "away_goals": away_goals,
                "probability": probability
            })

            if home_goals > away_goals:
                home_win += probability
            elif home_goals == away_goals:
                draw += probability
            else:
                away_win += probability

            if home_goals + away_goals > 2:
                over_25 += probability
            else:
                under_25 += probability

            if home_goals > 0 and away_goals > 0:
                btts_yes += probability
            else:
                btts_no += probability

    total = home_win + draw + away_win

    if total > 0:
        home_win /= total
        draw /= total
        away_win /= total

    score_probabilities.sort(
        key=lambda x: x["probability"],
        reverse=True
    )

    return {
        "home_win": home_win,
        "draw": draw,
        "away_win": away_win,
        "over_25": over_25,
        "under_25": under_25,
        "btts_yes": btts_yes,
        "btts_no": btts_no,
        "expected_home": expected_home,
        "expected_away": expected_away,
        "top_scores": score_probabilities[:5]
    }


# ============================================================
# WYŚWIETLANIE ANALIZY MECZU
# ============================================================

def show_form(form):
    results = form.get("form", "")

    if not results or results == "BRAK DANYCH":
        st.caption("Brak wystarczających danych o ostatniej formie.")
        return

    html = '<div class="form-row">'

    for result in results:
        css_class = {
            "W": "form-win",
            "D": "form-draw",
            "L": "form-loss"
        }.get(result, "form-draw")

        html += f'<span class="form-pill {css_class}">{result}</span>'

    html += "</div>"

    st.markdown(html, unsafe_allow_html=True)


def show_analysis(match, all_matches):
    prepared = prepare_match(match, all_matches)

    home = prepared["home"]
    away = prepared["away"]

    home_form = prepared["home_form"]
    away_form = prepared["away_form"]

    st.markdown(
        f"""
        <div class="match-hero">
            <div class="match-team">
                <div class="match-team-name">{home}</div>
                <div class="match-team-label">GOSPODARZE</div>
            </div>
            <div class="match-vs">VS</div>
            <div class="match-team">
                <div class="match-team-name">{away}</div>
                <div class="match-team-label">GOŚCIE</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True
    )

    if prepared["date"]:
        st.caption(
            "Termin: "
            + prepared["date"].strftime("%d.%m.%Y • %H:%M")
        )

    st.markdown("### 📊 Ostatnia forma")

    col1, col2 = st.columns(2)

    with col1:
        st.markdown(f"**{home}**")
        show_form(home_form)

        st.metric(
            "Średnia goli strzelonych",
            f"{home_form['average_scored']:.2f}"
        )

        st.metric(
            "Średnia goli straconych",
            f"{home_form['average_conceded']:.2f}"
        )

    with col2:
        st.markdown(f"**{away}**")
        show_form(away_form)

        st.metric(
            "Średnia goli strzelonych",
            f"{away_form['average_scored']:.2f}"
        )

        st.metric(
            "Średnia goli straconych",
            f"{away_form['average_conceded']:.2f}"
        )

    analysis = calculate_model(home_form, away_form)

    st.markdown("---")
    st.markdown("### 🧠 Prawdopodobieństwo wyniku")

    c1, c2, c3 = st.columns(3)

    c1.metric("1 — wygrana gospodarzy", f"{percentage(analysis['home_win'])}%")
    c2.metric("X — remis", f"{percentage(analysis['draw'])}%")
    c3.metric("2 — wygrana gości", f"{percentage(analysis['away_win'])}%")

    st.markdown("### ⚽ Gole")

    c1, c2 = st.columns(2)

    c1.metric(
        "Over 2.5",
        f"{percentage(analysis['over_25'])}%"
    )

    c2.metric(
        "Under 2.5",
        f"{percentage(analysis['under_25'])}%"
    )

    c1, c2 = st.columns(2)

    c1.metric(
        "Obie strzelą — TAK",
        f"{percentage(analysis['btts_yes'])}%"
    )

    c2.metric(
        "Obie strzelą — NIE",
        f"{percentage(analysis['btts_no'])}%"
    )

    st.markdown("### 🎯 Przewidywana liczba goli")

    c1, c2 = st.columns(2)

    c1.metric(
        home,
        f"{analysis['expected_home']:.2f}"
    )

    c2.metric(
        away,
        f"{analysis['expected_away']:.2f}"
    )

    st.markdown("### 🔢 Najbardziej prawdopodobne wyniki")

    score_columns = st.columns(5)

    for index, score in enumerate(analysis["top_scores"]):
        with score_columns[index]:
            st.markdown(
                f"""
                <div class="score-card">
                    <div class="score-number">{score['score']}</div>
                    <div class="score-percent">
                        {percentage(score['probability'])}%
                    </div>
                </div>
                """,
                unsafe_allow_html=True
            )

    outcomes = {
        "1": analysis["home_win"],
        "X": analysis["draw"],
        "2": analysis["away_win"]
    }

    best_prediction = max(outcomes, key=outcomes.get)
    confidence = percentage(outcomes[best_prediction])

    st.markdown("---")

    st.markdown(
        f"""
        <div class="prediction-card">
            <div class="prediction-label">PROGNOZA MODELU</div>
            <div class="prediction-main">{best_prediction}</div>
            <div class="prediction-confidence">
                Prawdopodobieństwo: {confidence}%
            </div>
            <div class="prediction-note">
                Wynik matematyczny modelu Poissona. Nie jest gwarancją wyniku.
            </div>
        </div>
        """,
        unsafe_allow_html=True
    )

    return {
        "home_team": home,
        "away_team": away,
        "prediction": best_prediction,
        "confidence": confidence,
        "expected_home": round(analysis["expected_home"], 2),
        "expected_away": round(analysis["expected_away"], 2),
        "top_score": analysis["top_scores"][0]["score"],
        "analysis": analysis
    }

# ============================================================
# CZĘŚĆ 3/3 — MENU, TERMINARZ, ANALIZA, HISTORIA
# ============================================================

# Dodatkowe style
st.markdown("""
<style>
.form-row {
    display: flex;
    gap: 7px;
    flex-wrap: wrap;
    margin: 10px 0 16px 0;
}
.form-pill {
    width: 31px;
    height: 31px;
    border-radius: 9px;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    font-weight: 800;
    font-size: 13px;
}
.form-win { background: #123d2b; color: #43e59a; }
.form-draw { background: #403718; color: #f5ce61; }
.form-loss { background: #481e25; color: #ff7180; }

.match-hero {
    display: flex;
    align-items: center;
    justify-content: space-around;
    gap: 15px;
    padding: 28px 18px;
    border: 1px solid rgba(255,255,255,.09);
    border-radius: 18px;
    background: linear-gradient(130deg, #17251f, #171b20);
    margin: 15px 0;
}
.match-team { text-align: center; flex: 1; min-width: 0; }
.match-team-name {
    font-size: clamp(17px, 3vw, 25px);
    font-weight: 800;
    overflow-wrap: anywhere;
}
.match-team-label {
    color: #8d9b93;
    font-size: 10px;
    letter-spacing: 2px;
    margin-top: 7px;
}
.match-vs {
    color: #47df98;
    font-weight: 900;
    font-size: 18px;
}
.score-card {
    text-align: center;
    padding: 13px 5px;
    border: 1px solid rgba(255,255,255,.1);
    border-radius: 12px;
    background: #171d20;
}
.score-number { font-size: 21px; font-weight: 900; }
.score-percent { color: #49df99; font-size: 12px; margin-top: 5px; }
.prediction-card {
    text-align: center;
    padding: 25px;
    border-radius: 18px;
    border: 1px solid rgba(68,225,151,.3);
    background: linear-gradient(135deg, #142d23, #18211f);
    margin: 18px 0;
}
.prediction-label {
    font-size: 11px;
    letter-spacing: 3px;
    color: #8da99a;
}
.prediction-main {
    font-size: 65px;
    line-height: 1.2;
    font-weight: 900;
    color: #4be39a;
}
.prediction-confidence { font-size: 17px; font-weight: 700; }
.prediction-note { color: #93a099; font-size: 11px; margin-top: 10px; }
div[data-testid="stSidebar"] {
    border-right: 1px solid rgba(255,255,255,.08);
}
div[data-testid="stSidebar"] button {
    border-radius: 10px;
}
@media(max-width:600px) {
    .match-hero { padding: 20px 8px; }
    .score-card { padding: 10px 2px; }
    .score-number { font-size: 17px; }
}
</style>
""", unsafe_allow_html=True)


# ============================================================
# STAN APLIKACJI
# ============================================================

if "page" not in st.session_state:
    st.session_state.page = "TERMINARZ"

if "selected_match" not in st.session_state:
    st.session_state.selected_match = None

if "matches_cache" not in st.session_state:
    st.session_state.matches_cache = []

if "last_refresh" not in st.session_state:
    st.session_state.last_refresh = None


def open_analysis(match):
    st.session_state.selected_match = match
    st.session_state.page = "ANALIZA MECZU"


def open_calendar():
    st.session_state.page = "TERMINARZ"
    st.session_state.selected_match = None


# ============================================================
# MENU BOCZNE
# ============================================================

with st.sidebar:
    st.markdown("""
    <div style="padding:10px 0 25px 0;">
        <div style="font-size:12px;letter-spacing:4px;color:#48df99;font-weight:900;">
            FOOTBALL
        </div>
        <div style="font-size:27px;font-weight:900;letter-spacing:-1px;">
            AI <span style="color:#48df99;">PRO</span>
        </div>
        <div style="font-size:10px;color:#87938c;letter-spacing:2px;">
            FOOTBALL INTELLIGENCE
        </div>
    </div>
    """, unsafe_allow_html=True)

    st.markdown("#### MENU")

    if st.button("📅  TERMINARZ", use_container_width=True):
        st.session_state.page = "TERMINARZ"
        st.session_state.selected_match = None
        st.rerun()

    if st.button("🧠  ANALIZA MECZU", use_container_width=True):
        st.session_state.page = "ANALIZA MECZU"
        st.rerun()

    if st.button("📚  HISTORIA PROGNOZ", use_container_width=True):
        st.session_state.page = "HISTORIA"
        st.rerun()

    st.markdown("---")

    st.markdown("#### STATUS")

    st.markdown(
        '<span style="color:#49df99;">●</span> Aplikacja aktywna',
        unsafe_allow_html=True
    )

    st.caption("Model matematyczny: Poisson")
    st.caption("Dane: API Ninjas")
    st.caption("Baza prognoz: Supabase")

    st.markdown("---")

    if st.button("🔄  ODŚWIEŻ DANE", use_container_width=True):
        st.session_state.matches_cache = []
        st.session_state.last_refresh = None
        st.rerun()


# ============================================================
# POBIERANIE MECZÓW
# ============================================================

if not st.session_state.matches_cache:
    with st.spinner("Pobieranie terminarza i wyników..."):
        try:
            matches, api_errors = load_all_matches()
            st.session_state.matches_cache = matches or []
            st.session_state.last_refresh = datetime.now(WARSAW)

            if api_errors:
                st.session_state.api_errors = api_errors
        except Exception as error:
            st.session_state.matches_cache = []
            st.error(f"Nie udało się pobrać danych: {error}")

all_matches = st.session_state.matches_cache


# Automatyczne rozliczenie zakończonych spotkań
if all_matches:
    settle_predictions(all_matches)


# ============================================================
# STRONA: TERMINARZ
# ============================================================

if st.session_state.page == "TERMINARZ":

    st.markdown("## 📅 TERMINARZ MECZÓW")
    st.caption("Wybierz spotkanie, aby przejść do pełnej analizy.")

    if not all_matches:
        st.warning(
            "Nie udało się pobrać meczów. Sprawdź klucz API Ninjas "
            "i ustawienia API w sekretach Streamlit."
        )

    else:
        today = datetime.now(WARSAW).date()

        filter_col1, filter_col2, filter_col3 = st.columns(3)

        with filter_col1:
            date_filter = st.selectbox(
                "DATA",
                ["Wszystkie", "Dzisiaj", "Przyszłe", "Zakończone"]
            )

        with filter_col2:
            league_filter = st.selectbox(
                "LIGA",
                ["Wszystkie"] + sorted(
                    list({
                        str(m.get("league") or m.get("competition") or "Inne")
                        for m in all_matches
                    })
                )
            )

        with filter_col3:
            search_team = st.text_input(
                "SZUKAJ DRUŻYNY",
                placeholder="Np. Arsenal"
            )

        visible_matches = []

        for match in all_matches:
            match_date = get_match_datetime(match)
            status = get_match_status(match)
            home, away = get_match_teams(match)

            if date_filter == "Dzisiaj":
                if not match_date or match_date.date() != today:
                    continue

            elif date_filter == "Przyszłe":
                if status in ["FINISHED", "FT", "AET", "PEN"]:
                    continue
                if match_date and match_date.date() < today:
                    continue

            elif date_filter == "Zakończone":
                if status not in ["FINISHED", "FT", "AET", "PEN", "MATCH FINISHED"]:
                    continue

            league = str(
                match.get("league")
                or match.get("competition")
                or "Inne"
            )

            if league_filter != "Wszystkie" and league != league_filter:
                continue

            if search_team and search_team.lower() not in (
                home + " " + away
            ).lower():
                continue

            visible_matches.append(match)

        visible_matches.sort(
            key=lambda m: get_match_datetime(m)
            or datetime.max.replace(tzinfo=WARSAW)
        )

        st.markdown(
            f"**Znalezione spotkania: {len(visible_matches)}**"
        )

        for index, match in enumerate(visible_matches):
            home, away = get_match_teams(match)
            match_date = get_match_datetime(match)
            status = get_match_status(match)
            home_score, away_score = get_match_score(match)

            date_text = (
                match_date.strftime("%d.%m.%Y • %H:%M")
                if match_date
                else "Termin nieznany"
            )

            if status in ["FINISHED", "FT", "AET", "PEN", "MATCH FINISHED"]:
                status_text = "ZAKOŃCZONY"
                score_text = (
                    f"{home_score} : {away_score}"
                    if home_score is not None
                    else "Zakończony"
                )
            else:
                status_text = "NADCHODZĄCY"
                score_text = "VS"

            with st.container(border=True):
                left, center, right = st.columns([3, 1, 3])

                with left:
                    st.markdown(f"**{home}**")

                with center:
                    st.markdown(
                        f"<div style='text-align:center;font-weight:900;"
                        f"font-size:18px;color:#49df99;'>{score_text}</div>",
                        unsafe_allow_html=True
                    )

                with right:
                    st.markdown(
                        f"<div style='text-align:right;font-weight:700;'>"
                        f"{away}</div>",
                        unsafe_allow_html=True
                    )

                info_col1, info_col2 = st.columns([2, 1])

                with info_col1:
                    st.caption(f"🕒 {date_text}  •  {status_text}")

                with info_col2:
                    if st.button(
                        "ANALIZUJ →",
                        key=f"analyze_{index}",
                        use_container_width=True
                    ):
                        open_analysis(match)
                        st.rerun()


# ============================================================
# STRONA: ANALIZA MECZU
# ============================================================

elif st.session_state.page == "ANALIZA MECZU":

    st.markdown("## 🧠 ANALIZA MECZU")
    st.caption("Zaawansowana analiza statystyczna spotkania.")

    if st.session_state.selected_match is not None:

        if st.button("← POWRÓT DO TERMINARZA"):
            open_calendar()
            st.rerun()

        result = show_analysis(
            st.session_state.selected_match,
            all_matches
        )

        st.markdown("---")
        st.markdown("### 💾 Zapisz prognozę")

        if st.button(
            "ZAPISZ PROGNOZĘ W HISTORII",
            type="primary",
            use_container_width=True
        ):
            prediction_to_save = {
                "home_team": result["home_team"],
                "away_team": result["away_team"],
                "prediction": result["prediction"],
                "confidence": result["confidence"],
                "expected_home": result["expected_home"],
                "expected_away": result["expected_away"],
                "top_score": result["top_score"],
                "settled": False
            }

            success = save_prediction(prediction_to_save)

            if success:
                st.success("Prognoza została zapisana.")
            else:
                st.error(
                    "Nie udało się zapisać prognozy. "
                    "Sprawdź połączenie z Supabase."
                )

    else:
        st.info(
            "Wybierz mecz z terminarza, aby uruchomić analizę."
        )

        if st.button("PRZEJDŹ DO TERMINARZA", type="primary"):
            open_calendar()
            st.rerun()


# ============================================================
# STRONA: HISTORIA PROGNOZ
# ============================================================

elif st.session_state.page == "HISTORIA":

    st.markdown("## 📚 HISTORIA PROGNOZ")
    st.caption("Zapisane analizy i rozliczone typy.")

    history = load_history()

    if not history:
        st.info(
            "Historia jest pusta. Zapisz pierwszą prognozę w zakładce Analiza meczu."
        )

    else:
        total = len(history)
        settled = [
            p for p in history
            if p.get("settled") in [True, "true", "True", 1]
        ]

        correct = [
            p for p in settled
            if p.get("correct") in [True, "true", "True", 1]
        ]

        accuracy = (
            len(correct) / len(settled) * 100
            if settled else 0
        )

        metric1, metric2, metric3 = st.columns(3)

        metric1.metric("WSZYSTKIE PROGNOZY", total)
        metric2.metric("ROZLICZONE", len(settled))
        metric3.metric("SKUTECZNOŚĆ", f"{accuracy:.1f}%")

        st.markdown("---")

        for index, prediction in enumerate(history):

            home = prediction.get("home_team", "Gospodarze")
            away = prediction.get("away_team", "Goście")
            predicted = prediction.get("prediction", "-")
            confidence = prediction.get("confidence", "-")

            is_settled = prediction.get("settled") in [
                True, "true", "True", 1
            ]

            if is_settled:
                is_correct = prediction.get("correct") in [
                    True, "true", "True", 1
                ]

                result_label = (
                    "TRAFIONA" if is_correct else "NIETRAFIONA"
                )

                result_color = (
                    "#49df99" if is_correct else "#ff7180"
                )
            else:
                result_label = "OCZEKUJE"
                result_color = "#f3ca60"

            with st.container(border=True):

                col1, col2 = st.columns([3, 1])

                with col1:
                    st.markdown(f"**{home} — {away}**")
                    st.caption(
                        f"Prognoza: {predicted}  •  "
                        f"Pewność modelu: {confidence}%"
                    )

                    actual_score = prediction.get("actual_score")

                    if actual_score:
                        st.caption(f"Wynik końcowy: {actual_score}")

                with col2:
                    st.markdown(
                        f"<div style='text-align:right;font-size:12px;"
                        f"font-weight:900;color:{result_color};'>"
                        f"{result_label}</div>",
                        unsafe_allow_html=True
                    )


# ============================================================
# STOPKA
# ============================================================

st.markdown("---")

st.markdown(
    """
    <div style="text-align:center;padding:15px 0;color:#77847c;">
        <div style="font-size:13px;font-weight:900;letter-spacing:3px;">
            FOOTBALL <span style="color:#49df99;">AI PRO</span>
        </div>
        <div style="font-size:10px;margin-top:6px;">
            ANALIZA STATYSTYCZNA • MODEL POISSONA • HISTORIA PROGNOZ
        </div>
        <div style="font-size:10px;margin-top:8px;">
            Prognozy mają charakter informacyjny i nie gwarantują wyników.
        </div>
    </div>
    """,
    unsafe_allow_html=True
)
