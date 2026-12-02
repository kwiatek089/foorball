
import streamlit as st
import requests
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
SEASON = 2026
TZ = ZoneInfo("Europe/Warsaw")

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
    background-color: #080d18;
    color: #ffffff;
}
section[data-testid="stSidebar"] {
    background-color: #101827;
}
div[data-testid="stMetric"] {
    background: #152238;
    padding: 15px;
    border-radius: 12px;
}
.stButton button {
    background: #ff6b00;
    color: white;
    border: 0;
    border-radius: 9px;
    font-weight: bold;
    width: 100%;
}
.stButton button:hover {
    background: #ff8c32;
    color: white;
}
.match-card {
    background: #111d30;
    border: 1px solid #263750;
    padding: 17px;
    border-radius: 13px;
    margin-bottom: 10px;
}
</style>
""", unsafe_allow_html=True)

# ==========================================
# SECRETS I SUPABASE
# ==========================================

def get_secret(name):
    try:
        return st.secrets[name]
    except Exception:
        return None

API_KEY = get_secret("API_NINJAS_KEY")
SUPABASE_URL = get_secret("SUPABASE_URL")
SUPABASE_KEY = get_secret("SUPABASE_KEY")

@st.cache_resource
def get_supabase():
    if not SUPABASE_URL or not SUPABASE_KEY:
        return None
    return create_client(SUPABASE_URL, SUPABASE_KEY)

db = get_supabase()

# ==========================================
# API NINJAS
# ==========================================

def get_league_matches(league):
    if not API_KEY:
        raise Exception(
            "Brak API_NINJAS_KEY w Secrets aplikacji Streamlit."
        )

    headers = {"X-Api-Key": API_KEY}
    all_matches = []
    offset = 0

    # Maksymalnie 20 stron, aby uniknąć zapętlenia
    for _ in range(20):
        params = {
            "league": league,
            "season": SEASON,
            "offset": offset
        }

        response = requests.get(
            f"{API_URL}/soccermatches",
            headers=headers,
            params=params,
            timeout=20
        )

        if response.status_code != 200:
            raise Exception(
                f"API Ninjas ({response.status_code}): "
                f"{response.text[:300]}"
            )

        data = response.json()

        if not isinstance(data, list):
            raise Exception("API zwróciło nieprawidłowe dane.")

        all_matches.extend(data)

        if len(data) < 50:
            break

        offset += 50

    return all_matches


@st.cache_data(ttl=900)
def load_all_matches():
    matches = []
    errors = []

    for league_name, league_code in LEAGUES.items():
        try:
            data = get_league_matches(league_code)
            for match in data:
                match["_league_name"] = league_name
            matches.extend(data)
        except Exception as e:
            errors.append(f"{league_name}: {e}")

    return matches, errors


# ==========================================
# DATY I DRUŻYNY
# ==========================================

def get_kickoff(match):
    value = match.get("start_time")

    if not value:
        return None

    try:
        return datetime.fromisoformat(
            value.replace("Z", "+00:00")
        ).astimezone(TZ)
    except Exception:
        return None


def get_team_name(team):
    if isinstance(team, dict):
        return team.get("name", "Nieznana drużyna")
    return str(team or "Nieznana drużyna")


def get_team_id(team):
    if isinstance(team, dict):
        return team.get("team_id") or team.get("name")
    return str(team or "")


def get_score(match):
    try:
        return (
            int(match["home_score"]),
            int(match["away_score"])
        )
    except (TypeError, ValueError, KeyError):
        return None


# ==========================================
# SUPABASE - HISTORIA
# ==========================================

def save_prediction(match, result):
    if not db:
        raise Exception("Brak połączenia z Supabase.")

    home = get_team_name(match.get("home_team"))
    away = get_team_name(match.get("away_team"))
    kickoff = get_kickoff(match)

    if not kickoff:
        raise Exception("Nie udało się odczytać daty meczu.")

    row = {
        "fixture_id": str(match["game_id"]),
        "league": match.get("league", ""),
        "match_date": kickoff.isoformat(),
        "home_team": home,
        "away_team": away,
        "predicted_home_goals": result["home_goals"],
        "predicted_away_goals": result["away_goals"],
        "prediction_1x2": result["one_x_two"],
        "prediction_btts": result["btts"],
        "prediction_over25": result["over25"],
        "status": "pending"
    }

    existing = (
        db.table("predictions")
        .select("id")
        .eq("fixture_id", str(match["game_id"]))
        .execute()
    )

    if existing.data:
        raise Exception("Ta analiza jest już zapisana w historii.")

    db.table("predictions").insert(row).execute()


def get_history():
    if not db:
        return []

    response = (
        db.table("predictions")
        .select("*")
        .order("created_at", desc=True)
        .limit(200)
        .execute()
    )

    return response.data or []


def settle_predictions(matches):
    if not db:
        return 0

    pending = (
        db.table("predictions")
        .select("*")
        .eq("status", "pending")
        .limit(500)
        .execute()
    ).data or []

    by_id = {
        str(m.get("game_id")): m
        for m in matches
    }

    settled = 0

    for prediction in pending:
        fixture_id = str(prediction.get("fixture_id"))
        match = by_id.get(fixture_id)

        if not match or match.get("status") != "final":
            continue

        score = get_score(match)

        if score is None:
            continue

        home_goals, away_goals = score

        db.table("predictions").update({
            "actual_home_goals": home_goals,
            "actual_away_goals": away_goals,
            "status": "finished"
        }).eq("fixture_id", fixture_id).execute()

        settled += 1

    return settled


# ==========================================
# MODEL POISSONA
# ==========================================

def poisson_probability(lam, goals):
    if lam <= 0:
        return 1.0 if goals == 0 else 0.0

    return (
        math.exp(-lam) *
        (lam ** goals) /
        math.factorial(goals)
    )


def team_form(team_id, matches):
    games = []

    for match in matches:
        if match.get("status") != "final":
            continue

        home_id = get_team_id(match.get("home_team"))
        away_id = get_team_id(match.get("away_team"))

        if team_id not in (home_id, away_id):
            continue

        score = get_score(match)

        if score is None:
            continue

        hg, ag = score

        if team_id == home_id:
            gf, ga = hg, ag
        else:
            gf, ga = ag, hg

        games.append((gf, ga))

    games = games[-5:]

    if not games:
        return 1.35, 1.35, "Brak danych"

    scored = sum(x[0] for x in games) / len(games)
    conceded = sum(x[1] for x in games) / len(games)

    return scored, conceded, " | ".join(
        f"{x[0]}:{x[1]}" for x in games
    )


def analyze_match(match, all_matches):
    league = match.get("league")

    league_matches = [
        m for m in all_matches
        if m.get("league") == league
        and m.get("status") == "final"
        and get_score(m) is not None
    ]

    home_scores = []
    away_scores = []

    for m in league_matches:
        hg, ag = get_score(m)
        home_scores.append(hg)
        away_scores.append(ag)

    if home_scores:
        avg_home = sum(home_scores) / len(home_scores)
        avg_away = sum(away_scores) / len(away_scores)
    else:
        avg_home = 1.45
        avg_away = 1.20

    home_id = get_team_id(match.get("home_team"))
    away_id = get_team_id(match.get("away_team"))

    home_scored, home_conceded, home_form = team_form(
        home_id, all_matches
    )
    away_scored, away_conceded, away_form = team_form(
        away_id, all_matches
    )

    # Połączenie średniej ligowej i ostatniej formy
    expected_home = (
        0.55 * avg_home +
        0.225 * home_scored +
        0.225 * away_conceded
    )

    expected_away = (
        0.55 * avg_away +
        0.225 * away_scored +
        0.225 * home_conceded
    )

    expected_home = max(0.15, min(expected_home, 4.5))
    expected_away = max(0.15, min(expected_away, 4.5))

    home_win = 0
    draw = 0
    away_win = 0
    btts = 0
    over25 = 0
    scores = []

    for h in range(9):
        for a in range(9):
            probability = (
                poisson_probability(expected_home, h) *
                poisson_probability(expected_away, a)
            )

            scores.append((h, a, probability))

            if h > a:
                home_win += probability
            elif h == a:
                draw += probability
            else:
                away_win += probability

            if h > 0 and a > 0:
                btts += probability

            if h + a > 2:
                over25 += probability

    one_x_two = max(
        [
            ("1", home_win),
            ("X", draw),
            ("2", away_win)
        ],
        key=lambda x: x[1]
    )[0]

    return {
        "home_goals": round(expected_home, 2),
        "away_goals": round(expected_away, 2),
        "home_win": home_win * 100,
        "draw": draw * 100,
        "away_win": away_win * 100,
        "btts": btts * 100,
        "over25": over25 * 100,
        "one_x_two": one_x_two,
        "top_scores": sorted(
            scores,
            key=lambda x: x[2],
            reverse=True
        )[:5],
        "home_form": home_form,
        "away_form": away_form
    }


# ==========================================
# NAGŁÓWEK
# ==========================================

st.title("⚽ FOOTBALL AI")
st.caption("Analiza meczów • Model Poissona • Historia prognoz")

if not API_KEY:
    st.error(
        "Nie znaleziono API_NINJAS_KEY. "
        "Dodaj ten klucz w Secrets aplikacji Streamlit."
    )
    st.stop()

if not db:
    st.error(
        "Brak SUPABASE_URL lub SUPABASE_KEY w Secrets Streamlit."
    )
    st.stop()


# ==========================================
# MENU
# ==========================================

page = st.sidebar.radio(
    "MENU",
    [
        "📅 TERMINARZ",
        "🧠 ANALIZA MECZU",
        "📊 HISTORIA"
    ],
    key="main_page"
)

if st.sidebar.button("🔄 ODŚWIEŻ DANE"):
    load_all_matches.clear()
    st.session_state.pop("active_match_id", None)
    st.rerun()


# ==========================================
# POBIERANIE DANYCH
# ==========================================

with st.spinner("Pobieranie meczów i wyników..."):
    try:
        all_matches, errors = load_all_matches()
    except Exception as e:
        st.error(f"Błąd pobierania danych: {e}")
        st.stop()

if errors:
    with st.expander("Problemy z pobieraniem lig"):
        for error in errors:
            st.warning(error)

if not all_matches:
    st.error(
        "Nie pobrano żadnych meczów. "
        "Sprawdź klucz API i jego limity."
    )
    st.stop()

try:
    settled = settle_predictions(all_matches)
    if settled:
        st.success(f"Automatycznie rozliczono typy: {settled}")
except Exception as e:
    st.warning(f"Nie udało się rozliczyć historii: {e}")


# ==========================================
# TERMINARZ
# ==========================================

now = datetime.now(TZ)

upcoming = []

for match in all_matches:
    kickoff = get_kickoff(match)

    if not kickoff:
        continue

    if (
        kickoff >= now
        and match.get("status") == "scheduled"
    ):
        upcoming.append(match)

upcoming.sort(key=lambda m: get_kickoff(m) or now)


if page == "📅 TERMINARZ":
    st.header("📅 NADCHODZĄCE MECZE")

    selected_league = st.selectbox(
        "Wybierz ligę",
        ["Wszystkie ligi"] + list(LEAGUES.keys())
    )

    filtered = upcoming

    if selected_league != "Wszystkie ligi":
        code = LEAGUES[selected_league]
        filtered = [
            m for m in upcoming
            if m.get("league") == code
        ]

    st.write(f"Znaleziono meczów: **{len(filtered)}**")

    for match in filtered:
        home = get_team_name(match.get("home_team"))
        away = get_team_name(match.get("away_team"))
        kickoff = get_kickoff(match)

        st.markdown(
            f"""
            <div class="match-card">
                <b>{match.get('_league_name', match.get('league', ''))}</b>
                <h3>{home} — {away}</h3>
                📅 {kickoff.strftime('%d.%m.%Y')} 
                | 🕒 {kickoff.strftime('%H:%M')}
            </div>
            """,
            unsafe_allow_html=True
        )

        if st.button(
            "🧠 ANALIZUJ MECZ",
            key=f"analyze_{match['game_id']}"
        ):
            st.session_state["active_match_id"] = str(
                match["game_id"]
            )
            st.session_state["main_page"] = "🧠 ANALIZA MECZU"
            st.rerun()


# ==========================================
# ANALIZA MECZU
# ==========================================

if page == "🧠 ANALIZA MECZU":
    st.header("🧠 ANALIZA MECZU")

    active_id = st.session_state.get("active_match_id")

    if active_id:
        selected_match = next(
            (
                m for m in all_matches
                if str(m.get("game_id")) == active_id
            ),
            None
        )
    else:
        selected_match = None

    if not selected_match:
        candidates = [
            m for m in all_matches
            if m.get("status") == "scheduled"
            and get_kickoff(m)
            and get_kickoff(m) >= now
        ]

        candidates.sort(key=lambda m: get_kickoff(m) or now)

        if not candidates:
            st.info("Brak dostępnych nadchodzących meczów.")
        else:
            labels = {
                f"{get_team_name(m.get('home_team'))} — "
                f"{get_team_name(m.get('away_team'))} "
                f"({get_kickoff(m).strftime('%d.%m %H:%M')})":
                str(m["game_id"])
                for m in candidates
            }

            chosen_label = st.selectbox(
                "Wybierz mecz do analizy",
                list(labels.keys())
            )

            if st.button("ANALIZUJ WYBRANY MECZ"):
                st.session_state["active_match_id"] = labels[
                    chosen_label
                ]
                st.rerun()

            selected_match = next(
                (
                    m for m in candidates
                    if str(m["game_id"]) == labels[chosen_label]
                ),
                None
            )

    if selected_match:
        home = get_team_name(selected_match.get("home_team"))
        away = get_team_name(selected_match.get("away_team"))
        kickoff = get_kickoff(selected_match)

        st.subheader(f"{home} — {away}")

        if kickoff:
            st.caption(kickoff.strftime("%d.%m.%Y, %H:%M"))

        with st.spinner("Obliczanie prognozy..."):
            result = analyze_match(selected_match, all_matches)

        st.subheader("⚽ PRZEWIDYWANY WYNIK")

        col1, col2, col3 = st.columns(3)
        col1.metric(home, result["home_goals"])
        col2.metric("VS", " ")
        col3.metric(away, result["away_goals"])

        st.divider()
        st.subheader("📊 SZANSE 1X2")

        c1, c2, c3 = st.columns(3)
        c1.metric("1 — Gospodarze", f"{result['home_win']:.1f}%")
        c2.metric("X — Remis", f"{result['draw']:.1f}%")
        c3.metric("2 — Goście", f"{result['away_win']:.1f}%")

        st.divider()
        st.subheader("🎯 POZOSTAŁE PROGNOZY")

        c1, c2 = st.columns(2)
        c1.metric("BTTS — obie strzelą", f"{result['btts']:.1f}%")
        c2.metric("Over 2.5 gola", f"{result['over25']:.1f}%")

        st.divider()
        st.subheader("🔢 NAJBARDZIEJ PRAWDOPODOBNE WYNIKI")

        for h, a, probability in result["top_scores"]:
            st.write(
                f"**{h}:{a}** — {probability * 100:.1f}%"
            )

        st.divider()
        st.subheader("📈 FORMA OSTATNICH MECZÓW")

        c1, c2 = st.columns(2)
        c1.write(f"**{home}**")
        c1.write(result["home_form"])
        c2.write(f"**{away}**")
        c2.write(result["away_form"])

        st.caption(
            "Prognoza statystyczna na podstawie danych sezonowych "
            "i ostatnich dostępnych wyników. Nie gwarantuje rezultatu."
        )

        if st.button("💾 ZAPISZ ANALIZĘ W HISTORII"):
            try:
                save_prediction(selected_match, result)
                st.success("Analiza została zapisana!")
            except Exception as e:
                st.error(f"Błąd zapisu: {e}")

        if st.button("⬅️ WRÓĆ DO TERMINARZA"):
            st.session_state.pop("active_match_id", None)
            st.session_state["main_page"] = "📅 TERMINARZ"
            st.rerun()


# ==========================================
# HISTORIA
# ==========================================

if page == "📊 HISTORIA":
    st.header("📊 HISTORIA ANALIZ")

    try:
        history = get_history()

        if not history:
            st.info("Nie masz jeszcze zapisanych analiz.")
        else:
            total = len(history)
            finished = [
                p for p in history
                if p.get("status") == "finished"
            ]
            pending = [
                p for p in history
                if p.get("status") == "pending"
            ]

            c1, c2, c3 = st.columns(3)
            c1.metric("Wszystkie analizy", total)
            c2.metric("Rozliczone", len(finished))
            c3.metric("Oczekujące", len(pending))

            correct = 0

            for p in finished:
                actual_h = p.get("actual_home_goals")
                actual_a = p.get("actual_away_goals")

                if actual_h is None or actual_a is None:
                    continue

                prediction = p.get("prediction_1x2")

                if actual_h > actual_a:
                    actual = "1"
                elif actual_h == actual_a:
                    actual = "X"
                else:
                    actual = "2"

                if prediction == actual:
                    correct += 1

            if finished:
                accuracy = correct / len(finished) * 100
                st.metric("Skuteczność 1X2", f"{accuracy:.1f}%")

            st.divider()

            for p in history:
                home = p.get("home_team", "?")
                away = p.get("away_team", "?")

                with st.expander(f"{home} — {away}"):
                    st.write(f"Liga: {p.get('league')}")
                    st.write(f"Data: {p.get('match_date')}")
                    st.write(
                        "Prognoza: "
                        f"{p.get('predicted_home_goals')} : "
                        f"{p.get('predicted_away_goals')}"
                    )
                    st.write(f"Typ 1X2: {p.get('prediction_1x2')}")
                    st.write(f"BTTS: {p.get('prediction_btts')}")
                    st.write(f"Over 2.5: {p.get('prediction_over25')}")

                    if p.get("status") == "finished":
                        st.success(
                            "Wynik końcowy: "
                            f"{p.get('actual_home_goals')} : "
                            f"{p.get('actual_away_goals')}"
                        )
                    else:
                        st.info("Oczekuje na wynik końcowy.")

    except Exception as e:
        st.error(f"Błąd historii: {e}")


# ==========================================
# STOPKA
# ==========================================

st.divider()
st.caption(
    "FOOTBALL AI • Analiza statystyczna • "
    "Dane API Ninjas • Historia Supabase"
)
st.caption(
    "Wyniki są rozliczane przy odświeżeniu lub ponownym "
    "uruchomieniu aplikacji, a nie w tle bez przerwy."
)
