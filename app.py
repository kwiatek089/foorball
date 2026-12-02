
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

API_URL = "https://api.football-data.org/v4"
WARSAW = ZoneInfo("Europe/Warsaw")

LEAGUES = {
    "Premier League 🇬🇧": "PL",
    "La Liga 🇪🇸": "PD",
    "Serie A 🇮🇹": "SA",
    "Bundesliga 🇩🇪": "BL1",
    "Ligue 1 🇫🇷": "FL1"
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
# FOOTBALL-DATA.ORG
# ==========================================

def api_headers():
    return {
        "X-Auth-Token": st.secrets["FOOTBALL_DATA_TOKEN"]
    }


@st.cache_data(ttl=1800, show_spinner=False)
def get_competition_matches(league_code, token, date_from, date_to):
    url = f"{API_URL}/competitions/{league_code}/matches"

    response = requests.get(
        url,
        headers={"X-Auth-Token": token},
        params={
            "dateFrom": date_from,
            "dateTo": date_to
        },
        timeout=25
    )

    if response.status_code == 403:
        raise Exception(
            "Ta liga lub zakres danych nie jest dostępny w Twoim planie."
        )

    if response.status_code == 429:
        raise Exception(
            "Przekroczono limit zapytań. Spróbuj ponownie za minutę."
        )

    response.raise_for_status()
    return response.json().get("matches", [])


def load_all_matches():
    try:
        token = st.secrets["FOOTBALL_DATA_TOKEN"]
    except Exception:
        st.error("Brak FOOTBALL_DATA_TOKEN w ustawieniach Secrets.")
        return [], {}

    today = datetime.now(WARSAW).date()
    date_from = (today - timedelta(days=65)).isoformat()
    date_to = (today + timedelta(days=14)).isoformat()

    all_matches = []
    errors = {}

    for league_name, code in LEAGUES.items():
        try:
            matches = get_competition_matches(
                code,
                token,
                date_from,
                date_to
            )

            for match in matches:
                match["league_name"] = league_name

            all_matches.extend(matches)

        except Exception as error:
            errors[league_name] = str(error)

    return all_matches, errors


# ==========================================
# FORMA DRUŻYN
# ==========================================

def team_form(team_id, matches):
    finished = []

    for match in matches:
        if match.get("status") != "FINISHED":
            continue

        home = match.get("homeTeam", {})
        away = match.get("awayTeam", {})
        score = match.get("score", {}).get("fullTime", {})

        home_goals = score.get("home")
        away_goals = score.get("away")

        if home_goals is None or away_goals is None:
            continue

        if home.get("id") == team_id:
            finished.append({
                "date": match.get("utcDate", ""),
                "scored": home_goals,
                "conceded": away_goals
            })

        elif away.get("id") == team_id:
            finished.append({
                "date": match.get("utcDate", ""),
                "scored": away_goals,
                "conceded": home_goals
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
    home = match.get("homeTeam", {})
    away = match.get("awayTeam", {})

    home_form = team_form(home.get("id"), all_matches)
    away_form = team_form(away.get("id"), all_matches)

    kickoff = datetime.fromisoformat(
        match["utcDate"].replace("Z", "+00:00")
    ).astimezone(WARSAW)

    return {
        "id": match["id"],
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
# WYŚWIETLANIE ANALIZY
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
# MENU I POBIERANIE MECZÓW
# ==========================================

st.sidebar.title("⚽ FOOTBALL AI")

page = st.sidebar.radio(
    "MENU",
    [
        "📅 TERMINARZ",
        "🧠 ANALIZA MECZU",
        "📊 HISTORIA",
        "✍️ WPISZ WYNIK"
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
# TERMINARZ
# ==========================================

if page == "📅 TERMINARZ":

    st.header("📅 TERMINARZ SPOTKAŃ")

    st.caption(
        "Automatyczne mecze z football-data.org"
    )

    if not st.session_state["all_matches"]:
        with st.spinner("Pobieranie terminarza i wyników..."):
            raw_matches, errors = load_all_matches()

            prepared = []

            for match in raw_matches:
                if match.get("status") not in [
                    "SCHEDULED", "TIMED", "IN_PLAY",
                    "PAUSED", "FINISHED"
                ]:
                    continue

                try:
                    prepared.append(
                        prepare_match(match, raw_matches)
                    )
                except Exception:
                    continue

            st.session_state["all_matches"] = prepared
            st.session_state["api_errors"] = errors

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
        and m["status"] in ["SCHEDULED", "TIMED"]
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
        m for m in st.session_state.get("all_matches", [])
        if m["status"] in ["SCHEDULED", "TIMED"]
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
                        "fixture_id": int(match["id"]),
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
        st.info("Najpierw pobierz terminarz w zakładce TERMINARZ.")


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
            rows.append({
                "Data": item.get("match_date", ""),
                "Liga": item.get("league", ""),
                "Mecz": f"{item.get('home_team', '')} - {item.get('away_team', '')}",
                "Prognoza": item.get("prediction_1x2", ""),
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
# WPISYWANIE WYNIKU
# ==========================================

elif page == "✍️ WPISZ WYNIK":

    st.header("✍️ WPISZ WYNIK MECZU")

    history = load_history()

    pending = [
        x for x in history
        if x.get("status") == "pending"
    ]

    if pending:

        options = {
            f"{x['home_team']} - {x['away_team']} | {x.get('league', '')}": x
            for x in pending
        }

        selected_label = st.selectbox(
            "Wybierz mecz:",
            list(options.keys())
        )

        selected = options[selected_label]

        c1, c2 = st.columns(2)

        with c1:
            home_result = st.number_input(
                "Gole gospodarzy",
                min_value=0,
                max_value=30,
                value=0
            )

        with c2:
            away_result = st.number_input(
                "Gole gości",
                min_value=0,
                max_value=30,
                value=0
            )

        if st.button("💾 ZAPISZ WYNIK", use_container_width=True):

            db = get_supabase()

            if db is not None:
                try:
                    db.table("predictions").update({
                        "actual_home_goals": int(home_result),
                        "actual_away_goals": int(away_result),
                        "status": "finished"
                    }).eq(
                        "fixture_id",
                        selected["fixture_id"]
                    ).execute()

                    st.success("Wynik zapisany!")
                    st.rerun()

                except Exception as error:
                    st.error(f"Błąd zapisu: {error}")
            else:
                st.error("Brak połączenia z Supabase.")

    else:
        st.info("Nie ma oczekujących prognoz.")


# ==========================================
# STOPKA
# ==========================================

st.divider()

st.caption(
    "FOOTBALL AI | Automatyczny terminarz | Model statystyczny"
)
