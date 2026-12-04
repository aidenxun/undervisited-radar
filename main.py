#!/usr/bin/env python3
"""Undervisited Radar: rank the next Roblox breakout.

Reads one snapshot (games with 14 daily visit counts) and writes the
ranked list of at most 10 eligible games (visits < 25,000) most likely to
pass 100,000 visits within the next 30 days.

I/O (per the kit RULES.txt, which overrides the brief's stdin/stdout):
  - if /input contains *.in files: read each /input/<id>.in, write
    {"ranked": [...]} to /output/<id>.out for each.
  - otherwise: read one snapshot JSON from stdin, print {"ranked": [...]}.

Stdlib only, deterministic, no network, no subprocess, no randomness.

How it ranks (tuned on the 12 public practice snapshots, p01-p12):
  1. Spike trap: many games show one huge day then fade. A plain
     log-linear slope and a last-3-days mean are both fooled by that.
     So the level is the MEDIAN of the last 7 days' nonzero counts
     (a spike day cannot move a median), and growth is measured two
     ways: the log-linear slope over all 14 days AND the median of the
     day-to-day log differences (a steady grower has most daily diffs
     positive; a spiker has one huge diff and the rest ~0/negative).
  2. Staying power: the rules say it shows, noisily, in the share of
     visits that became favorites and in session length, so both enter
     the score (log-scaled favorites ratio, linear session length).
  3. Coverage: median level divided by the daily rate the game still
     needs ((100,000 - visits) / 30). A game already running near the
     required rate with steady growth is a far better bet than a
     high-level game that is flat or fading.
  4. Consistency: the fraction of day-to-day diffs that are positive.
     Steady growers are consistent; flat/noisy games are not.
  5. Nothing-broke-out weeks: the platform itself drifts down in those
     weeks. The log-fit slope and the last-3/first-3 ratio of the
     ESTABLISHED games' (visits >= 25,000) aggregate daily visits
     separate them cleanly on all 12 practice sets (nothing weeks:
     slope -0.018..-0.011, ratio 0.85..0.88; breakout weeks: slope
     >= -0.006, ratio >= 0.98). When both signals agree the week is
     dead, the program outputs an empty list, which scores 1.0 on such
     a week and 0.0 if it guessed wrong -- so the rule requires BOTH
     signals, with thresholds set mid-gap.

  Score = 1.0*log1p(coverage) + 3.0*max(0, robust_slope)
        + 3.0*max(0, logfit_slope) + 0.7*log1p(20*favorites_ratio)
        + 0.4*(avg_session_min/20) + 0.4*log1p(base_level/300)
        + 0.7*(fraction of positive daily diffs)

  Known limits (honest): a slice of breakouts is invisible in the
  snapshot -- brand-new launches with 1-3 days of history, and games
  flat at the snapshot that only start rising afterwards. Nothing in
  the data predicts those, so they are missed; the score above is
  tuned to win on the predictable majority instead.
"""

import json
import math
import os
import statistics
import sys

ELIGIBLE_MAX = 25000
TARGET = 100000
DAYS = 30
MAX_PICKS = 10
# Empty-week thresholds: set mid-gap between the practice nothing weeks
# (inel slope -0.018..-0.011, ratio 0.85..0.88) and breakout weeks
# (inel slope >= -0.006, ratio >= 0.98). Both must fire.
DEAD_SLOPE = -0.0085
DEAD_RATIO = 0.93


def logfit(values):
    """Slope of log(value) against day index over nonzero days."""
    xs = [i for i, x in enumerate(values) if x > 0]
    ys = [math.log(x) for x in values if x > 0]
    if len(xs) < 3:
        return 0.0
    mx = sum(xs) / len(xs)
    my = sum(ys) / len(ys)
    den = sum((x - mx) ** 2 for x in xs)
    if den <= 0:
        return 0.0
    return sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / den


def robust_growth(daily):
    """Median day-to-day log difference and share of positive diffs."""
    diffs = [math.log(b) - math.log(a)
             for a, b in zip(daily, daily[1:]) if a > 0 and b > 0]
    if not diffs:
        return 0.0, 0.0
    pos = sum(1 for d in diffs if d > 0) / len(diffs)
    return statistics.median(diffs), pos


def base_level(daily):
    """Spike-proof recent level: median of the last 7 nonzero counts."""
    recent = [x for x in daily[-7:] if x > 0]
    if len(recent) >= 3:
        return float(statistics.median(recent))
    nz = [x for x in daily if x > 0]
    return float(nz[-1]) if nz else 0.0


def game_score(g):
    daily = g["daily_visits"]
    base = base_level(daily)
    rslope, frac_pos = robust_growth(daily)
    slope = logfit(daily)
    fav_ratio = g["favorites"] / max(1, g["visits"])
    need = max(1, TARGET - g["visits"])
    coverage = base / max(1.0, need / float(DAYS))
    return (
        1.0 * math.log1p(coverage)
        + 3.0 * max(0.0, rslope)
        + 3.0 * max(0.0, slope)
        + 0.7 * math.log1p(20.0 * fav_ratio)
        + 0.4 * (g["avg_session_min"] / 20.0)
        + 0.4 * math.log1p(base / 300.0)
        + 0.7 * frac_pos
    )


def week_is_dead(games):
    """True when the platform-wide drift says nothing will break out."""
    established = [g for g in games if g["visits"] >= ELIGIBLE_MAX]
    pool = established if len(established) >= 5 else games
    if not pool:
        return False
    n = min(len(g["daily_visits"]) for g in pool)
    if n < 3:
        return False
    totals = [sum(g["daily_visits"][i] for g in pool) for i in range(n)]
    slope = logfit(totals)
    first = sum(totals[:3]) / 3.0
    last = sum(totals[-3:]) / 3.0
    ratio = last / first if first > 0 else 1.0
    return slope < DEAD_SLOPE and ratio < DEAD_RATIO


def rank(snapshot):
    games = snapshot.get("games", [])
    if week_is_dead(games):
        return []
    eligible = [g for g in games if g["visits"] < ELIGIBLE_MAX]
    # Deterministic order: score desc, then id asc (both runs must
    # write identical bytes).
    scored = sorted(eligible, key=lambda g: (-game_score(g), g["id"]))
    return [g["id"] for g in scored[:MAX_PICKS]]


def main():
    in_dir = "/input"
    out_dir = "/output"
    if os.path.isdir(in_dir) and any(
            f.endswith(".in") for f in os.listdir(in_dir)):
        os.makedirs(out_dir, exist_ok=True)
        for name in sorted(os.listdir(in_dir)):
            if not name.endswith(".in"):
                continue
            with open(os.path.join(in_dir, name), encoding="utf-8") as fh:
                snapshot = json.load(fh)
            picks = rank(snapshot)
            out_name = name[:-3] + ".out"
            with open(os.path.join(out_dir, out_name), "w",
                      encoding="utf-8") as fh:
                fh.write(json.dumps({"ranked": picks}) + "\n")
        return 0
    # Fallback: one snapshot on stdin, answer on stdout (brief's example).
    snapshot = json.load(sys.stdin)
    print(json.dumps({"ranked": rank(snapshot)}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
