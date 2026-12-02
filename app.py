
import streamlit as st
import requests
import pandas as pd
import math
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from supabase import create_client

# ==========================================
# KONFIGURACJA
# ==========================================

st.set_page_config(
    page_title="Football AI",
    page_icon="⚽",
    layout="wide"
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

def api_headers():
    return {
        "X-Api-Key": st.secrets["API_NINJAS_KEY"]
    }


def api_get(endpoint, params):
    response = requests.get(
        f"{API_URL}/{endpoint}",
        headers=api_headers(),
        params=params,
        timeout=30
    )

    if response.status_code == 401:
        raise Exception("Nieprawidłowy klucz API Ninjas.")

    if response.status_code == 403:
        raise Exception("Brak dostępu do tych danych w Twoim planie API.")

    if response.status_code == 429:
        raise Exception("Przekroczono limit zapytań API.")

    response.raise_for_status()
    data = response.json()

    if isinstance(data, dict) and data.get("error"):
        raise Exception(str(data["error"]))

    return data


@st.cache_data(ttl=1800, show_spinner=False)
def get_league_matches(league, season, api_key):
    all_matches = []
    offset = 0

    headers = {"X-Api-Key": api_key}

    while True:
        response = requests.get(
            f"{API_URL}/soccermatches",
            headers=headers,
            params={
                "league": league,
                "season": season,
                "offset": offset
            },
            timeout=30
        )

        if response.status_code == 401:
            raise Exception("Nieprawidłowy klucz API Ninjas.")
        if response.status_code == 403:
            raise Exception("Brak dostępu do danych tej ligi.")
        if response.status_code == 429:
            raise Exception("Przekroczono limit API.")

        response.raise_for_status()
        batch = response.json()

        if not isinstance(batch, list) or not batch:
            break

        all_matches.extend(batch)

        if len(batch) < 50:
            break

        offset += 50

    return all_matches


def load_all_matches():
    try:
        api_key = st.secrets["API_NINJAS_KEY"]
    except Exception:
        st.error("Brak API_NINJAS_KEY w ustawieniach Secrets.")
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


# ==========================================
# AUTOMATYCZNE ROZLICZANIE WYNIKÓW
# ==========================================

def settle_predictions(matches):
    db = get_supabase()

    if db is None:
        return

    try:
        result = (
            db.table("predictions")
            .select("*")
            .eq("status", "pending")
            .execute()
        )

        pending = result.data or []
        by_id = {
            str(match.get("game_id")): match
            for match in matches
            if match.get("game_id")
        }

        for prediction in pending:
            fixture_id = str(prediction.get("fixture_id"))
            match = by_id.get(fixture_id)

            if not match:
                continue

            if match.get("status") != "final":
                continue

            home_score = match.get("home_score")
            away_score = match.get("away_score")

            if home_score is None or away_score is None:
                continue

            db.table("predictions").update({
                "actual_home_goals": int(home_score),
                "actual_away_goals": int(away_score),
                "status": "finished"
            }).eq(
                "fixture_id",
                fixture_id
            ).execute()

    except Exception as error:
        st.warning(f"Automatyczne rozliczanie: {error}")


# ==========================================
# FORMA DRUŻYN
# ==========================================

def team_form(team_id, matches):
    finished = []

    for match in matches:
        if match.get("status") != "final":
            continue

        home = match.get("home_team") or {}
        away = match.get("away_team") or {}

        home_goals = match.get("home_score")
        away_goals = match.get("away_score")

        if home_goals is None or away_goals is None:
            continue

        if home.get("team_id") == team_id:
            finished.append({
                "date": match.get("start_time", ""),
                "scored": int(home_goals),
                "conceded": int(away_goals)
            })

        elif away.get("team_id") == team_id:
            finished.append({
                "date": match.get("start_time", ""),
                "scored": int(away_goals),
                "conceded": int(home_goals)
            })

    finished.sort(key=lambda x: x["date"], reverse=True)
    last_five = finished[:5]

    if not last_five:
        return {
            "scored": 1.35,
            "conceded": 1.35,
            "count": 0
        }

    return {
        "scored": sum(x["scored"] for x in last_five) / len(last_five),
        "conceded": sum(x["conceded"] for x in last_five) / len(last_five),
        "count": len(last_five)
    }


def prepare_match(match, all_matches):
    home = match.get("home_team") or {}
    away = match.get("away_team") or {}

    home_form = team_form(home.get("team_id"), all_matches)
    away_form = team_form(away.get("team_id"), all_matches)

    kickoff_text = match.get("start_time")

    kickoff = datetime.fromisoformat(
        kickoff_text.replace("Z", "+00:00")
    ).astimezone(WARSAW)

    return {
        "id": str(match.get("game_id")),
        "league": match.get("league_name", match.get("league", "")),
        "home": home.get("name", "Gospodarze"),
        "away": away.get("name", "Goście"),
        "date": kickoff.strftime("%d.%m.%Y %H:%M"),
        "match_date": kickoff.isoformat(),
        "status": match.get("status"),
        "home_scored": home_form["scored"],
        "home_conceded": home_form["conceded"],
        "away_scored": away_form["scored"],
        "away_conceded": away_form["conceded"],
        "home_games": home_form["count"],
        "away_games": away_form["count"]
    }


# ==========================================
# MODEL POISSONA
# ==========================================

def poisson_probability(goals, expected):
    if expected <= 0:
        return 1.0 if goals == 0 else 0.0

    return (
        math.exp(-expected)
        * expected ** goals
        / math.factorial(goals)
    )


def percentage(value):
    return f"{value * 100:.1f}%"


def calculate_model(home_scored, home_conceded,
                    away_scored, away_conceded):

    expected_home = (home_scored + away_conceded) / 2
    expected_away = (away_scored + home_conceded) / 2

    home_probs = [
        poisson_probability(i, expected_home)
        for i in range(11)
    ]

    away_probs = [
        poisson_probability(i, expected_away)
        for i in range(11)
    ]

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
            p = home_probs[h] * away_probs[a]

            if h > a:
                home_win += p
            elif h == a:
                draw += p
            else:
                away_win += p

            if h > 0 and a > 0:
                btts += p

            if h + a >= 2:
                over_15 += p

            if h + a >= 3:
                over_25 += p

            if h + a >= 4:
                over_35 += p

            scores.append((h, a, p))

    scores.sort(key=lambda x: x[2], reverse=True)

    total = home_win + draw + away_win

    if total:
        home_win /= total
        draw /= total
        away_win /= total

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

def show_analysis(match):
    model = calculate_model(
        match["home_scored"],
        match["home_conceded"],
        match["away_scored"],
        match["away_conceded"]
    )

    st.header("📊 ANALIZA SPOTKANIA")
    st.subheader(f"🏆 {match['home']} – {match['away']}")
    st.caption(f"{match['league']} | {match['date']}")

    if match["home_games"] < 5 or match["away_games"] < 5:
        st.warning(
            "Nie udało się pobrać pełnych 5 ostatnich spotkań "
            "jednej lub obu drużyn. Analiza może być mniej dokładna."
        )

    st.divider()
    st.subheader("1. Prognoza – 1X2")

    c1, c2, c3 = st.columns(3)
    c1.metric("1 – Gospodarze", percentage(model["home_win"]))
    c2.metric("X – Remis", percentage(model["draw"]))
    c3.metric("2 – Goście", percentage(model["away_win"]))

    st.divider()
    st.subheader("2. Forma – ostatnie mecze")

    c1, c2 = st.columns(2)

    with c1:
        st.markdown(f"### 🏠 {match['home']}")
        st.metric("Średnia strzelonych", f"{match['home_scored']:.2f}")
        st.metric("Średnia straconych", f"{match['home_conceded']:.2f}")
        st.caption(f"Liczba meczów: {match['home_games']}")

    with c2:
        st.markdown(f"### ✈️ {match['away']}")
        st.metric("Średnia strzelonych", f"{match['away_scored']:.2f}")
        st.metric("Średnia straconych", f"{match['away_conceded']:.2f}")
        st.caption(f"Liczba meczów: {match['away_games']}")

    st.divider()
    st.subheader("3. Model Poissona")

    c1, c2 = st.columns(2)
    c1.metric("Oczekiwane gole gospodarzy", f"{model['home_goals']:.2f}")
    c2.metric("Oczekiwane gole gości", f"{model['away_goals']:.2f}")

    st.markdown("### 🎯 Prawdopodobieństwo 1X2")

    c1, c2, c3 = st.columns(3)
    c1.metric("1", percentage(model["home_win"]))
    c2.metric("X", percentage(model["draw"]))
    c3.metric("2", percentage(model["away_win"]))

    st.progress(model["home_win"])
    st.caption("Wygrana gospodarzy")

    st.progress(model["draw"])
    st.caption("Remis")

    st.progress(model["away_win"])
    st.caption("Wygrana gości")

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

    st.dataframe(table, use_container_width=True, hide_index=True)

    st.markdown("### 🥅 Najbardziej prawdopodobne wyniki")

    score_rows = [
        {
            "Wynik": f"{h}:{a}",
            "Prawdopodobieństwo": percentage(p)
        }
        for h, a, p in model["scores"]
    ]

    st.dataframe(
        pd.DataFrame(score_rows),
        use_container_width=True,
        hide_index=True
    )

    winner = max([
        ("1", model["home_win"]),
        ("X", model["draw"]),
        ("2", model["away_win"])
    ], key=lambda x: x[1])

    st.success(f"🤖 Główna prognoza: {winner[0]}")

    return model


# ==========================================
# MENU
# ==========================================

st.sidebar.title("⚽ FOOTBALL AI")

page = st.sidebar.radio(
    "MENU",
    [
        "📅 TERMINARZ",
        "🧠 ANALIZA MECZU",
        "📊 HISTORIA"
    ]
)

league_filter = st.sidebar.selectbox(
    "Wybierz ligę",
    ["Wszystkie ligi"] + list(LEAGUES.keys())
)

if "selected_match" not in st.session_state:
    st.session_state["selected_match"] = None

if "analysis_saved" not in st.session_state:
    st.session_state["analysis_saved"] = False

if "all_matches" not in st.session_state:
    st.session_state["all_matches"] = []

if st.sidebar.button("🔄 ODŚWIEŻ TERMINARZ"):
    st.cache_data.clear()
    st.session_state["all_matches"] = []
    st.rerun()


# ==========================================
# POBIERANIE MECZÓW
# ==========================================

if not st.session_state["all_matches"]:
    with st.spinner("Pobieranie terminarza i wyników..."):
        raw_matches, errors = load_all_matches()

        prepared = []

        for match in raw_matches:
            if match.get("status") not in [
                "scheduled", "in_progress", "final"
            ]:
                continue

            try:
                prepared.append(
                    prepare_match(match, raw_matches)
                )
            except Exception:
                continue

        st.session_state["all_matches"] = prepared
        st.session_state["raw_matches"] = raw_matches
        st.session_state["api_errors"] = errors

        settle_predictions(raw_matches)


all_matches = st.session_state["all_matches"]

# ==========================================
# TERMINARZ
# ==========================================

if page == "📅 TERMINARZ":

    st.header("📅 TERMINARZ SPOTKAŃ")
    st.caption("Automatyczne mecze z API Ninjas")

    matches = all_matches

    if league_filter != "Wszystkie ligi":
        matches = [
            m for m in matches
            if m["league"] == league_filter
        ]

    now = datetime.now(WARSAW)
    limit_date = now + timedelta(days=30)

    upcoming = [
        m for m in matches
        if now <= datetime.fromisoformat(m["match_date"]) <= limit_date
        and m["status"] == "scheduled"
    ]

    upcoming.sort(key=lambda x: x["match_date"])

    st.metric("Nadchodzące mecze", len(upcoming))

    if upcoming:
        rows = []

        for m in upcoming:
            rows.append({
                "Data": m["date"],
                "Liga": m["league"],
                "Mecz": f"{m['home']} – {m['away']}"
            })

        st.dataframe(
            pd.DataFrame(rows),
            use_container_width=True,
            hide_index=True
        )

        labels = {
            f"{m['date']} | {m['home']} - {m['away']} | {m['league']}": m
            for m in upcoming
        }

        selected_label = st.selectbox(
            "Wybierz mecz do analizy:",
            list(labels.keys())
        )

        if st.button("🧠 ANALIZUJ MECZ", use_container_width=True):
            st.session_state["selected_match"] = labels[selected_label]
            st.session_state["analysis_saved"] = False
            st.rerun()

    else:
        st.info("Nie znaleziono nadchodzących spotkań w tym zakresie.")

    errors = st.session_state.get("api_errors", {})

    if errors:
        with st.expander("Informacje o niedostępnych ligach"):
            for league, error in errors.items():
                st.warning(f"{league}: {error}")


# ==========================================
# ANALIZA MECZU
# ==========================================

elif page == "🧠 ANALIZA MECZU":

    st.header("🧠 ANALIZA WYBRANEGO MECZU")

    matches = [
        m for m in all_matches
        if m["status"] == "scheduled"
    ]

    if league_filter != "Wszystkie ligi":
        matches = [
            m for m in matches
            if m["league"] == league_filter
        ]

    if matches:
        labels = {
            f"{m['date']} | {m['home']} - {m['away']}": m
            for m in matches
        }

        selected_label = st.selectbox(
            "Wybierz spotkanie:",
            list(labels.keys())
        )

        if st.button("🧠 URUCHOM ANALIZĘ", use_container_width=True):
            st.session_state["selected_match"] = labels[selected_label]
            st.session_state["analysis_saved"] = False

        match = st.session_state.get("selected_match")

        if match:
            model = show_analysis(match)

            if model and not st.session_state["analysis_saved"]:
                if st.button("💾 ZAPISZ PROGNOZĘ", use_container_width=True):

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
                        "predicted_home_goals": model["home_goals"],
                        "predicted_away_goals": model["away_goals"],
                        "prediction_1x2": winner,
                        "prediction_btts": "TAK" if model["btts"] >= 0.5 else "NIE",
                        "prediction_over25": "TAK" if model["over_25"] >= 0.5 else "NIE",
                        "status": "pending"
                    }

                    if save_prediction(data):
                        st.session_state["analysis_saved"] = True
                        st.success("Prognoza zapisana!")


    else:
        st.info("Nie znaleziono nadchodzących meczów.")


# ==========================================
# HISTORIA
# ==========================================

elif page == "📊 HISTORIA":

    st.header("📊 HISTORIA PROGNOZ")

    history = load_history()

    if history:
        total = len(history)

        finished = [
            x for x in history
            if x.get("status") == "finished"
        ]

        pending = total - len(finished)
        correct = 0

        for item in finished:
            h = item.get("actual_home_goals")
            a = item.get("actual_away_goals")

            if h is None or a is None:
                continue

            actual = "1" if h > a else "X" if h == a else "2"

            if actual == item.get("prediction_1x2"):
                correct += 1

        accuracy = correct / len(finished) * 100 if finished else 0

        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Wszystkie prognozy", total)
        c2.metric("Zakończone mecze", len(finished))
        c3.metric("Oczekujące", pending)
        c4.metric("Skuteczność 1X2", f"{accuracy:.1f}%")

        rows = []

        for item in history:
            actual_home = item.get("actual_home_goals")
            actual_away = item.get("actual_away_goals")

            score = (
                f"{actual_home}:{actual_away}"
                if actual_home is not None and actual_away is not None
                else "-"
            )

            rows.append({
                "Data": item.get("match_date", ""),
                "Liga": item.get("league", ""),
                "Mecz": f"{item.get('home_team', '')} - {item.get('away_team', '')}",
                "Prognoza": item.get("prediction_1x2", ""),
                "Wynik": score,
                "Status": item.get("status", "")
            })

        st.dataframe(
            pd.DataFrame(rows),
            use_container_width=True,
            hide_index=True
        )

    else:
        st.info("Historia jest pusta.")


# ==========================================
# STOPKA
# ==========================================

st.divider()

st.caption(
    "FOOTBALL AI | API Ninjas | Automatyczny terminarz i wyniki | Model Poissona"
)
