
import streamlit as st
import requests
import pandas as pd
import math
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from supabase import create_client

st.set_page_config(page_title="Football AI", page_icon="⚽", layout="wide")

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

st.title("⚽ FOOTBALL AI")
st.write("Automatyczna analiza i prognozowanie meczów")


def get_headers():
    return {"x-apisports-key": st.secrets["API_FOOTBALL_KEY"]}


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


@st.cache_resource
def get_supabase():
    return create_client(
        st.secrets["SUPABASE_URL"],
        st.secrets["SUPABASE_KEY"]
    )


def to_float(value):
    if value is None:
        return None
    try:
        return float(str(value).replace(",", ".").replace("%", "").strip())
    except (ValueError, TypeError):
        return None


def get_nested(data, *keys):
    for key in keys:
        if not isinstance(data, dict):
            return None
        data = data.get(key)
    return data


def poisson_probability(goals, expected):
    if expected is None or expected < 0:
        return None
    return math.exp(-expected) * expected ** goals / math.factorial(goals)


def calculate_model(home_team, away_team):
    home_scored = to_float(get_nested(home_team, "last_5", "goals", "for", "average"))
    home_conceded = to_float(get_nested(home_team, "last_5", "goals", "against", "average"))
    away_scored = to_float(get_nested(away_team, "last_5", "goals", "for", "average"))
    away_conceded = to_float(get_nested(away_team, "last_5", "goals", "against", "average"))

    values = [home_scored, home_conceded, away_scored, away_conceded]
    if any(v is None for v in values):
        return None

    expected_home = (home_scored + away_conceded) / 2
    expected_away = (away_scored + home_conceded) / 2

    home_probs = [poisson_probability(i, expected_home) for i in range(9)]
    away_probs = [poisson_probability(i, expected_away) for i in range(9)]

    home_win = draw = away_win = btts = over_15 = over_25 = over_35 = 0
    scores = []

    for h in range(9):
        for a in range(9):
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


def percentage(value):
    if value is None:
        return "Brak danych"
    return f"{value * 100:.1f}%"


@st.cache_data(ttl=300)
def get_upcoming_matches():
    today = datetime.now(WARSAW).date()
    now = datetime.now(WARSAW)
    matches_by_id = {}

    for day_number in range(2):
        match_date = today + timedelta(days=day_number)

        fixtures = api_get("fixtures", {
            "date": match_date.isoformat(),
            "timezone": "Europe/Warsaw"
        })

        for match in fixtures:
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
    results = api_get("predictions", {"fixture": fixture_id})

    if not results:
        raise Exception("API nie zwróciło prognozy.")

    return results[0]

def show_analysis(prediction):
    predictions = prediction.get("predictions", {})
    percent = predictions.get("percent", {})
    teams = prediction.get("teams", {})
    home = teams.get("home", {})
    away = teams.get("away", {})

    home_name = home.get("name", "Gospodarze")
    away_name = away.get("name", "Goście")

    st.subheader(f"{home_name} – {away_name}")

    st.markdown("### Prognoza API-Football")

    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric("1", percent.get("home", "Brak danych"))
    with col2:
        st.metric("X", percent.get("draw", "Brak danych"))
    with col3:
        st.metric("2", percent.get("away", "Brak danych"))

    advice = predictions.get("advice")
    if advice:
        st.info(f"Wskazówka API: {advice}")

    winner = predictions.get("winner", {})
    if winner.get("name"):
        st.write(f"**Faworyt API:** {winner['name']}")

    st.markdown("### Forma drużyn")
    col1, col2 = st.columns(2)

    with col1:
        st.write(f"**{home_name}**")
        st.write(f"Forma: {home.get('league', {}).get('form', 'Brak danych')}")
        st.write(f"Bilans: {home.get('league', {}).get('goals', {}).get('for', {}).get('total', 'Brak danych')} strzelonych goli")

    with col2:
        st.write(f"**{away_name}**")
        st.write(f"Forma: {away.get('league', {}).get('form', 'Brak danych')}")
        st.write(f"Bilans: {away.get('league', {}).get('goals', {}).get('for', {}).get('total', 'Brak danych')} strzelonych goli")

    st.markdown("### Model matematyczny – Poisson")
    model = calculate_model(home, away)

    if model:
        col1, col2 = st.columns(2)
        with col1:
            st.metric(f"Oczekiwane gole – {home_name}", f"{model['home_goals']:.2f}")
        with col2:
            st.metric(f"Oczekiwane gole – {away_name}", f"{model['away_goals']:.2f}")

        st.markdown("**Szanse 1X2 według modelu:**")
        col1, col2, col3 = st.columns(3)
        col1.metric("1", percentage(model["home_win"]))
        col2.metric("X", percentage(model["draw"]))
        col3.metric("2", percentage(model["away_win"]))

        st.markdown("**Pozostałe rynki:**")
        col1, col2, col3 = st.columns(3)
        col1.metric("BTTS – TAK", percentage(model["btts"]))
        col2.metric("Over 1.5", percentage(model["over_15"]))
        col3.metric("Over 2.5", percentage(model["over_25"]))

        st.metric("Over 3.5", percentage(model["over_35"]))

        st.markdown("**Najbardziej prawdopodobne wyniki:**")
        for h, a, probability in model["scores"]:
            st.write(f"{h}:{a} — {percentage(probability)}")
    else:
        st.warning("Brak wystarczających danych do obliczenia modelu Poissona.")

    st.warning("Żadna prognoza nie gwarantuje wyniku ani zysku.")


def save_prediction(fixture_id, match, prediction):
    fixture = match.get("fixture", {})
    league = match.get("league", {})
    teams = match.get("teams", {})
    home = teams.get("home", {})
    away = teams.get("away", {})

    api_predictions = prediction.get("predictions", {})
    percent = api_predictions.get("percent", {})
    model = calculate_model(
        prediction.get("teams", {}).get("home", {}),
        prediction.get("teams", {}).get("away", {})
    )

    row = {
        "fixture_id": int(fixture_id),
        "league": league.get("name", "Nieznana liga"),
        "match_date": fixture.get("date"),
        "home_team": home.get("name", "Gospodarze"),
        "away_team": away.get("name", "Goście"),
        "prediction_1x2": str(api_predictions.get("winner", {}).get("name") or ""),
        "prediction_btts": percentage(model["btts"]) if model else "",
        "prediction_over25": percentage(model["over_25"]) if model else "",
        "status": "pending"
    }

    if model:
        row["predicted_home_goals"] = model["home_goals"]
        row["predicted_away_goals"] = model["away_goals"]

    get_supabase().table("predictions").upsert(
        row,
        on_conflict="fixture_id"
    ).execute()


def update_finished_results():
    db = get_supabase()
    response = (
        db.table("predictions")
        .select("*")
        .eq("status", "pending")
        .limit(30)
        .execute()
    )

    updated = 0

    for item in response.data:
        fixture_id = item["fixture_id"]

        try:
            fixtures = api_get("fixtures", {"id": fixture_id})

            if not fixtures:
                continue

            fixture = fixtures[0].get("fixture", {})
            goals = fixtures[0].get("goals", {})
            status = fixture.get("status", {}).get("short")

            if status in ["FT", "AET", "PEN"]:
                db.table("predictions").update({
                    "actual_home_goals": goals.get("home"),
                    "actual_away_goals": goals.get("away"),
                    "status": "finished"
                }).eq("fixture_id", fixture_id).execute()

                updated += 1

        except Exception:
            continue

    return updated


def show_history():
    st.subheader("📚 Historia prognoz")

    db = get_supabase()
    result = (
        db.table("predictions")
        .select("*")
        .order("match_date", desc=True)
        .limit(200)
        .execute()
    )

    records = result.data or []

    if not records:
        st.info("Nie ma jeszcze zapisanych prognoz.")
        return

    df = pd.DataFrame(records)

    finished = df[df["status"] == "finished"].copy()
    pending = df[df["status"] == "pending"].copy()

    col1, col2, col3 = st.columns(3)
    col1.metric("Wszystkie prognozy", len(df))
    col2.metric("Zakończone mecze", len(finished))
    col3.metric("Oczekujące", len(pending))

    if not finished.empty:
        correct = 0
        checked = 0

        for _, row in finished.iterrows():
            predicted = row.get("prediction_1x2")
            actual_home = row.get("actual_home_goals")
            actual_away = row.get("actual_away_goals")

            if pd.isna(actual_home) or pd.isna(actual_away):
                continue

            if predicted:
                actual = (
                    "home" if actual_home > actual_away
                    else "away" if actual_home < actual_away
                    else "draw"
                )

                # Porównujemy nazwę zwycięzcy z wynikiem meczu.
                if predicted == row.get("home_team") and actual == "home":
                    correct += 1
                elif predicted == row.get("away_team") and actual == "away":
                    correct += 1
                elif predicted == "Draw" and actual == "draw":
                    correct += 1

                checked += 1

        if checked:
            st.metric("Trafność wskazania zwycięzcy", f"{correct / checked * 100:.1f}%")

    columns = [
        "match_date", "league", "home_team", "away_team",
        "prediction_1x2", "actual_home_goals",
        "actual_away_goals", "status"
    ]

    available_columns = [c for c in columns if c in df.columns]
    st.dataframe(
        df[available_columns],
        use_container_width=True,
        hide_index=True
    )

st.divider()

tab_analysis, tab_history = st.tabs([
    "⚽ ANALIZA MECZÓW",
    "📚 HISTORIA I SKUTECZNOŚĆ"
])

with tab_analysis:
    league_choice = st.selectbox(
        "Wybierz ligę:",
        ["Wszystkie ligi"] + list(LEAGUES.keys())
    )

    if st.button("🔄 POBIERZ NADCHODZĄCE MECZE", use_container_width=True):
        try:
            with st.spinner("Pobieram terminarz..."):
                st.session_state["matches"] = get_upcoming_matches()
        except Exception as e:
            st.error(f"Błąd pobierania terminarza: {e}")

    matches = st.session_state.get("matches", [])

    if league_choice != "Wszystkie ligi":
        league_id = LEAGUES[league_choice]
        matches = [
            match for match in matches
            if match.get("league", {}).get("id") == league_id
        ]

    if matches:
        options = {}

        for match in matches:
            fixture = match.get("fixture", {})
            teams = match.get("teams", {})
            league = match.get("league", {})

            kickoff = datetime.fromisoformat(
                fixture["date"].replace("Z", "+00:00")
            ).astimezone(WARSAW)

            label = (
                f"{kickoff.strftime('%d.%m %H:%M')} | "
                f"{teams.get('home', {}).get('name')} – "
                f"{teams.get('away', {}).get('name')} "
                f"({league.get('name')})"
            )

            options[label] = fixture["id"]

        selected_label = st.selectbox(
            "Wybierz spotkanie do analizy:",
            list(options.keys())
        )

        fixture_id = options[selected_label]

        if st.button("🧠 ANALIZUJ MECZ", use_container_width=True):
            try:
                with st.spinner("Analizuję spotkanie..."):
                    prediction = get_prediction(fixture_id)

                    st.session_state["prediction"] = prediction
                    st.session_state["prediction_id"] = fixture_id

                    selected_match = next(
                        match for match in matches
                        if match["fixture"]["id"] == fixture_id
                    )

                    save_prediction(
                        fixture_id,
                        selected_match,
                        prediction
                    )

                st.success("Analiza wykonana i zapisana w historii.")

            except Exception as e:
                st.error(f"Błąd analizy lub zapisu: {e}")

        if (
            st.session_state.get("prediction_id") == fixture_id
            and st.session_state.get("prediction")
        ):
            show_analysis(st.session_state["prediction"])

    else:
        st.info("Kliknij POBIERZ NADCHODZĄCE MECZE, aby zobaczyć terminarz.")

with tab_history:
    st.subheader("📊 Historia i skuteczność prognoz")

    if st.button("🔄 AKTUALIZUJ WYNIKI", use_container_width=True):
        try:
            with st.spinner("Sprawdzam zakończone mecze..."):
                updated = update_finished_results()
            st.success(f"Zaktualizowano wyników: {updated}")
        except Exception as e:
            st.error(f"Błąd aktualizacji: {e}")

    try:
        show_history()
    except Exception as e:
        st.error(f"Nie udało się pobrać historii: {e}")

st.divider()
st.caption("FOOTBALL AI | Analiza piłkarska | Dane API-Football")
