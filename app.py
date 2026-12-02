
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
    color: white;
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
    color: white;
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


# ==========================================
# DATY I DRUŻYNY
# ==========================================

def get_match_datetime(match):
    value = match.get("start_time")

    if not value:
        value = match.get("date")

    if not value:
        return None

    try:
        dt = datetime.fromisoformat(
            str(value).replace("Z", "+00:00")
        )

        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=WARSAW)

        return dt.astimezone(WARSAW)

    except Exception:
        return None


def team_form(team_id, matches):
    finished = []

    for match in matches:
        if match.get("status") != "final":
            continue

        home = match.get("home_team") or {}
        away = match.get("away_team") or {}

        home_id = home.get("team_id")
        away_id = away.get("team_id")

        try:
            hg = int(match.get("home_score"))
            ag = int(match.get("away_score"))
        except (TypeError, ValueError):
            continue

        if home_id == team_id:
            finished.append({
                "date": match.get("start_time", ""),
                "scored": hg,
                "conceded": ag
            })

        elif away_id == team_id:
            finished.append({
                "date": match.get("start_time", ""),
                "scored": ag,
                "conceded": hg
            })

    finished.sort(
        key=lambda x: x["date"],
        reverse=True
    )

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

    home_id = home.get("team_id")
    away_id = away.get("team_id")

    home_form = team_form(home_id, all_matches)
    away_form = team_form(away_id, all_matches)

    kickoff = get_match_datetime(match)

    if kickoff is None:
        return None

    return {
        "id": str(match.get("game_id")),
        "league": match.get("league_name", "Nieznana liga"),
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
# AUTOMATYCZNE ROZLICZANIE
# ==========================================

def settle_predictions(all_matches):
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

        if not pending:
            return

        matches_by_id = {
            str(m.get("game_id")): m
            for m in all_matches
        }

        for prediction in pending:
            fixture_id = str(prediction.get("fixture_id"))
            match = matches_by_id.get(fixture_id)

            if not match or match.get("status") != "final":
                continue

            home_score = match.get("home_score")
            away_score = match.get("away_score")

            try:
                home_score = int(home_score)
                away_score = int(away_score)
            except (TypeError, ValueError):
                continue

            db.table("predictions").update({
                "actual_home_goals": home_score,
                "actual_away_goals": away_score,
                "status": "finished"
            }).eq(
                "fixture_id",
                prediction.get("fixture_id")
            ).execute()

    except Exception as error:
        st.warning(f"Nie udało się rozliczyć prognoz: {error}")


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


def calculate_model(
    home_scored,
    home_conceded,
    away_scored,
    away_conceded
):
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
# CALLBACKI MENU
# ==========================================

def open_analysis(match):
    st.session_state["selected_match"] = match
    st.session_state["analysis_saved"] = False
    st.session_state["main_page"] = "🧠 ANALIZA MECZU"


def open_calendar():
    st.session_state["main_page"] = "📅 TERMINARZ"


# ==========================================
# MENU
# ==========================================

if "main_page" not in st.session_state:
    st.session_state["main_page"] = "📅 TERMINARZ"

if "selected_match" not in st.session_state:
    st.session_state["selected_match"] = None

if "analysis_saved" not in st.session_state:
    st.session_state["analysis_saved"] = False

if "all_matches" not in st.session_state:
    st.session_state["all_matches"] = []

st.sidebar.title("⚽ FOOTBALL AI")

page = st.sidebar.radio(
    "MENU",
    [
        "📅 TERMINARZ",
        "🧠 ANALIZA MECZU",
        "📊 HISTORIA"
    ],
    key="main_page"
)

league_filter = st.sidebar.selectbox(
    "Wybierz ligę",
    ["Wszystkie ligi"] + list(LEAGUES.keys())
)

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
            try:
                item = prepare_match(match, raw_matches)
                if item:
                    prepared.append(item)
            except Exception:
                continue

        st.session_state["all_matches"] = prepared
        st.session_state["raw_matches"] = raw_matches
        st.session_state["api_errors"] = errors

        settle_predictions(raw_matches)


# ==========================================
# TERMINARZ
# ==========================================

if page == "📅 TERMINARZ":

    st.header("📅 TERMINARZ SPOTKAŃ")
    st.caption("Automatyczne mecze z API Ninjas")

    matches = st.session_state["all_matches"]

    if league_filter != "Wszystkie ligi":
        matches = [
            m for m in matches
            if m["league"] == league_filter
        ]

    now = datetime.now(WARSAW)

    upcoming = [
        m for m in matches
        if datetime.fromisoformat(m["match_date"]) >= now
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

        st.button(
            "🧠 ANALIZUJ MECZ",
            use_container_width=True,
            on_click=open_analysis,
            args=(labels[selected_label],)
        )

    else:
        st.info("Nie znaleziono nadchodzących spotkań.")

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

    match = st.session_state.get("selected_match")

    if match:

        model = show_analysis(match)

        if not st.session_state["analysis_saved"]:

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
            st.success("Ta prognoza została już zapisana.")

        st.button(
            "⬅️ WRÓĆ DO TERMINARZA",
            on_click=open_calendar,
            use_container_width=True
        )

    else:
        st.info("Wybierz mecz w terminarzu, aby rozpocząć analizę.")

        st.button(
            "⬅️ WRÓĆ DO TERMINARZA",
            on_click=open_calendar,
            use_container_width=True
        )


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

        accuracy = (
            correct / len(finished) * 100
            if finished else 0
        )

        c1, c2, c3, c4 = st.columns(4)

        c1.metric("Wszystkie prognozy", total)
        c2.metric("Zakończone mecze", len(finished))
        c3.metric("Oczekujące", pending)
        c4.metric("Skuteczność 1X2", f"{accuracy:.1f}%")

        rows = []

        for item in history:
            rows.append({
                "Data": item.get("match_date", ""),
                "Liga": item.get("league", ""),
                "Mecz": f"{item.get('home_team', '')} - {item.get('away_team', '')}",
                "Prognoza": item.get("prediction_1x2", ""),
                "Wynik": (
                    f"{item.get('actual_home_goals')}:{item.get('actual_away_goals')}"
                    if item.get("status") == "finished"
                    else "Oczekuje"
                ),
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
    "FOOTBALL AI | API Ninjas | Model statystyczny Poissona"
)
