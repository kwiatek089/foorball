
import streamlit as st
import pandas as pd
import math
from datetime import datetime, date, time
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

WARSAW = ZoneInfo("Europe/Warsaw")

LEAGUES = [
    "Premier League 🇬🇧",
    "La Liga 🇪🇸",
    "Serie A 🇮🇹",
    "Bundesliga 🇩🇪",
    "Ligue 1 🇫🇷",
    "Ekstraklasa 🇵🇱"
]

# ==========================================
# WYGLĄD – DOTYCHCZASOWY STYL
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
# SUPABASE – HISTORIA
# ==========================================

@st.cache_resource
def get_supabase():
    try:
        url = st.secrets["SUPABASE_URL"].rstrip("/")
        key = st.secrets["SUPABASE_KEY"]
        return create_client(url, key)
    except Exception:
        return None


def save_prediction(data):
    db = get_supabase()
    if db is None:
        return False

    try:
        db.table("predictions").insert(data).execute()
        return True
    except Exception as error:
        st.error(f"Błąd zapisu historii: {error}")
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
# MODEL POISSONA
# ==========================================

def poisson_probability(goals, expected):
    if expected < 0:
        return 0.0

    return (
        math.exp(-expected)
        * expected ** goals
        / math.factorial(goals)
    )


def percentage(value):
    return f"{value * 100:.1f}%"


def calculate_model(home_scored, home_conceded,
                    away_scored, away_conceded):

    values = [
        home_scored,
        home_conceded,
        away_scored,
        away_conceded
    ]

    if any(v < 0 or v > 10 for v in values):
        return None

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
    if total > 0:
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

    if model is None:
        st.error("Nie udało się obliczyć analizy.")
        return

    st.header("📊 ANALIZA SPOTKANIA")

    st.subheader(
        f"🏆 {match['home']} – {match['away']}"
    )

    st.caption(
        f"{match['league']} | {match['date']}"
    )

    st.divider()

    st.subheader("1. Prognoza – 1X2")

    c1, c2, c3 = st.columns(3)
    c1.metric("1 – Gospodarze", percentage(model["home_win"]))
    c2.metric("X – Remis", percentage(model["draw"]))
    c3.metric("2 – Goście", percentage(model["away_win"]))

    st.divider()

    st.subheader("2. Forma drużyn – ostatnie 5 meczów")

    c1, c2 = st.columns(2)

    with c1:
        st.markdown(f"### 🏠 {match['home']}")
        st.metric("Średnia strzelonych goli", match["home_scored"])
        st.metric("Średnia straconych goli", match["home_conceded"])

    with c2:
        st.markdown(f"### ✈️ {match['away']}")
        st.metric("Średnia strzelonych goli", match["away_scored"])
        st.metric("Średnia straconych goli", match["away_conceded"])

    st.divider()

    st.subheader("3. Własny model Poissona")

    c1, c2 = st.columns(2)
    c1.metric("Oczekiwane gole gospodarzy", f"{model['home_goals']:.2f}")
    c2.metric("Oczekiwane gole gości", f"{model['away_goals']:.2f}")

    st.markdown("### 🎯 Prawdopodobieństwo 1X2")

    c1, c2, c3 = st.columns(3)
    c1.metric("1", percentage(model["home_win"]))
    c2.metric("X", percentage(model["draw"]))
    c3.metric("2", percentage(model["away_win"]))

    st.progress(model["home_win"])
    st.caption("Prawdopodobieństwo wygranej gospodarzy")

    st.progress(model["draw"])
    st.caption("Prawdopodobieństwo remisu")

    st.progress(model["away_win"])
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

    winner = max(
        [
            ("1", model["home_win"]),
            ("X", model["draw"]),
            ("2", model["away_win"])
        ],
        key=lambda x: x[1]
    )

    st.success(f"🤖 Główna prognoza modelu: {winner[0]}")

    st.caption(
        "Model wykorzystuje ręcznie wprowadzone średnie z ostatnich "
        "5 spotkań. Prognozy są szacunkami, nie gwarancją wyniku."
    )

    return model


# ==========================================
# GŁÓWNA APLIKACJA
# ==========================================

if "matches" not in st.session_state:
    st.session_state["matches"] = []

if "selected_match" not in st.session_state:
    st.session_state["selected_match"] = None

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
    ["Wszystkie ligi"] + LEAGUES
)

# ==========================================
# TERMINARZ – RĘCZNE DODAWANIE MECZÓW
# ==========================================

if page == "📅 TERMINARZ":

    st.header("📅 TERMINARZ SPOTKAŃ")

    st.info(
        "Mecze dodajesz ręcznie. Aplikacja nie pobiera danych "
        "z żadnego zewnętrznego API."
    )

    with st.form("new_match_form"):

        st.subheader("➕ Dodaj spotkanie")

        league = st.selectbox("Liga", LEAGUES)

        c1, c2 = st.columns(2)

        with c1:
            home = st.text_input("Gospodarze")

        with c2:
            away = st.text_input("Goście")

        c1, c2 = st.columns(2)

        with c1:
            match_date = st.date_input("Data meczu", value=date.today())

        with c2:
            match_time = st.time_input(
                "Godzina meczu",
                value=time(18, 0)
            )

        st.divider()

        st.subheader("📊 Statystyki – ostatnie 5 meczów")

        c1, c2 = st.columns(2)

        with c1:
            st.markdown("### 🏠 Gospodarze")
            home_scored = st.number_input(
                "Średnia strzelonych goli",
                min_value=0.0, max_value=10.0,
                value=1.5, step=0.1,
                key="hs"
            )
            home_conceded = st.number_input(
                "Średnia straconych goli",
                min_value=0.0, max_value=10.0,
                value=1.0, step=0.1,
                key="hc"
            )

        with c2:
            st.markdown("### ✈️ Goście")
            away_scored = st.number_input(
                "Średnia strzelonych goli",
                min_value=0.0, max_value=10.0,
                value=1.3, step=0.1,
                key="as"
            )
            away_conceded = st.number_input(
                "Średnia straconych goli",
                min_value=0.0, max_value=10.0,
                value=1.2, step=0.1,
                key="ac"
            )

        submitted = st.form_submit_button(
            "➕ DODAJ MECZ DO TERMINARZA",
            use_container_width=True
        )

    if submitted:

        if not home.strip() or not away.strip():
            st.error("Wpisz nazwy obu drużyn.")
        elif home.strip().lower() == away.strip().lower():
            st.error("Drużyny muszą być różne.")
        else:
            kickoff = datetime.combine(
                match_date,
                match_time
            ).replace(tzinfo=WARSAW)

            match = {
                "id": int(datetime.now().timestamp() * 1000000),
                "league": league,
                "home": home.strip(),
                "away": away.strip(),
                "date": kickoff.strftime("%d.%m.%Y %H:%M"),
                "match_date": kickoff.isoformat(),
                "home_scored": float(home_scored),
                "home_conceded": float(home_conceded),
                "away_scored": float(away_scored),
                "away_conceded": float(away_conceded)
            }

            st.session_state["matches"].append(match)
            st.success("Mecz dodany do terminarza!")

    st.divider()

    st.subheader("🏆 NADCHODZĄCE SPOTKANIA")

    matches = st.session_state["matches"]

    if league_filter != "Wszystkie ligi":
        matches = [
            m for m in matches
            if m["league"] == league_filter
        ]

    matches = sorted(matches, key=lambda x: x["match_date"])

    if matches:
        rows = []

        for m in matches:
            rows.append({
                "Data": m["date"],
                "Liga": m["league"],
                "Mecz": f"{m['home']} - {m['away']}"
            })

        st.dataframe(
            pd.DataFrame(rows),
            use_container_width=True,
            hide_index=True
        )

        labels = {
            f"{m['date']} | {m['home']} - {m['away']} | {m['league']}": m["id"]
            for m in matches
        }

        selected_label = st.selectbox(
            "Wybierz spotkanie do analizy:",
            list(labels.keys())
        )

        if st.button("🧠 ANALIZUJ MECZ", use_container_width=True):
            selected_id = labels[selected_label]
            selected = next(
                m for m in matches if m["id"] == selected_id
            )
            st.session_state["selected_match"] = selected
            st.session_state["analysis_model"] = calculate_model(
                selected["home_scored"],
                selected["home_conceded"],
                selected["away_scored"],
                selected["away_conceded"]
            )
            st.session_state["analysis_saved"] = False
            st.rerun()

    else:
        st.info("Nie ma jeszcze meczów w terminarzu. Dodaj pierwszy mecz powyżej.")

# ==========================================
# ANALIZA MECZU
# ==========================================

elif page == "🧠 ANALIZA MECZU":

    st.header("🧠 ANALIZA WYBRANEGO MECZU")

    matches = st.session_state["matches"]

    if matches:
        labels = {
            f"{m['date']} | {m['home']} - {m['away']}": m["id"]
            for m in matches
        }

        selected_label = st.selectbox(
            "Wybierz spotkanie:",
            list(labels.keys())
        )

        if st.button("🧠 URUCHOM ANALIZĘ", use_container_width=True):
            selected_id = labels[selected_label]
            selected = next(
                m for m in matches if m["id"] == selected_id
            )
            st.session_state["selected_match"] = selected
            st.session_state["analysis_model"] = calculate_model(
                selected["home_scored"],
                selected["home_conceded"],
                selected["away_scored"],
                selected["away_conceded"]
            )
            st.session_state["analysis_saved"] = False

        match = st.session_state.get("selected_match")

        if match:
            model = show_analysis(match)

            if model and not st.session_state.get("analysis_saved", False):
                if st.button("💾 ZAPISZ PROGNOZĘ", use_container_width=True):
                    winner = max(
                        [
                            ("1", model["home_win"]),
                            ("X", model["draw"]),
                            ("2", model["away_win"])
                        ],
                        key=lambda x: x[1]
                    )[0]

                    data = {
                        "fixture_id": int(datetime.now().timestamp() * 1000000),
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
                        st.success("Prognoza zapisana w historii.")
                    else:
                        st.warning("Nie udało się zapisać prognozy. Sprawdź ustawienia Supabase.")

    else:
        st.info("Najpierw dodaj mecz w zakładce TERMINARZ.")

# ==========================================
# HISTORIA
# ==========================================

elif page == "📊 HISTORIA":

    st.header("📊 HISTORIA PROGNOZ")

    history = load_history()

    if history:

        total = len(history)
        finished = [x for x in history if x.get("status") == "finished"]
        pending = total - len(finished)

        correct = 0

        for item in finished:
            actual_home = item.get("actual_home_goals")
            actual_away = item.get("actual_away_goals")

            if actual_home is None or actual_away is None:
                continue

            actual = (
                "1" if actual_home > actual_away
                else "X" if actual_home == actual_away
                else "2"
            )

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

        st.divider()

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
        st.info("Historia jest pusta lub nie udało się połączyć z Supabase.")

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
            "Wybierz zakończony mecz:",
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
                    st.error(f"Błąd zapisu wyniku: {error}")
            else:
                st.error("Brak połączenia z Supabase.")

    else:
        st.info("Nie ma oczekujących prognoz do uzupełnienia.")

# ==========================================
# STOPKA
# ==========================================

st.divider()

st.caption(
    "FOOTBALL AI | Analiza piłkarska | Model statystyczny bez API-Football"
)
