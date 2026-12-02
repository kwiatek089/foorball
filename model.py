
import math

def poisson_probability(lam, goals):
    return (math.exp(-lam) * lam**goals) / math.factorial(goals)

def analyze_match(home_xg, away_xg):
    max_goals = 8

    home_probs = [
        poisson_probability(home_xg, i)
        for i in range(max_goals + 1)
    ]

    away_probs = [
        poisson_probability(away_xg, i)
        for i in range(max_goals + 1)
    ]

    home_win = 0
    draw = 0
    away_win = 0
    over_25 = 0

    for h in range(max_goals + 1):
        for a in range(max_goals + 1):
            probability = home_probs[h] * away_probs[a]

            if h > a:
                home_win += probability
            elif h == a:
                draw += probability
            else:
                away_win += probability

            if h + a > 2:
                over_25 += probability

    return {
        "home_win": round(home_win * 100, 2),
        "draw": round(draw * 100, 2),
        "away_win": round(away_win * 100, 2),
        "over_2_5": round(over_25 * 100, 2)
    }
