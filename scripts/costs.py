"""Cost of the local machine over its lifetime, compared with the cloud models.

  python3 scripts/costs.py [price in EUR] [active hours per day]
All assumptions are the constants below. Change them to your own situation.
"""
import sys

PRICE, SETUP = 3500, 8 * 50      # EUR: assumed device price (level of mid 2026), plus eight hours of setup at 50 EUR
YEARS, ACTIVE = 5, 0.25          # active share of the day (0.25 = six hours)
LOAD_W, IDLE_W = 100, 45         # load is an estimate, not measured at the plug; idle 42-47 W per ServeTheHome
POWER = 0.40                     # EUR per kWh
USD_PER_EUR = 1.0695             # ECB reference rate, 24 December 2026
# USD for the 150 runs of the five-trial test. Claude ran on a subscription, this is the same usage at API list prices.
CLOUD_USD = {"opus56": 65.56, "haiku55": 2.88, "sonnet56": 31.68, "gpt63": 64.12, "grok47": 53.28, "kimik31": 65.12, "ergo": 32.04}


def per_active_hour(price=PRICE + SETUP, active=ACTIVE):
    hours = 8760 * active
    power = (hours * LOAD_W + (8760 - hours) * IDLE_W) / 1000 * POWER
    return (price / YEARS + power) / hours


def cent_per_solved_run(model, summary, **kw):
    solved = 1.5 * summary["tools_five_trials"]["single_runs_pct"]   # of 150 runs
    if model in CLOUD_USD:
        return 100 * CLOUD_USD[model] / USD_PER_EUR / solved
    return 100 * summary["hours"]["automationbench_1_5"] * per_active_hour(**kw) / solved


if __name__ == "__main__":
    import json
    from pathlib import Path
    s = json.loads((Path(__file__).resolve().parent.parent / "results/summary.json").read_text())
    price = (float(sys.argv[1]) if len(sys.argv) > 1 else PRICE) + SETUP
    active = (float(sys.argv[2]) if len(sys.argv) > 2 else 24 * ACTIVE) / 24
    print(f"{price:.0f} EUR including setup, {24 * active:.1f} active hours per day: {per_active_hour(price, active):.2f} EUR per active hour")
    for m, e in s.items():
        if "cent_per_solved_run" in e:
            print(f"{m:15}{cent_per_solved_run(m, e, price=price, active=active):7.1f} cent per solved run")
