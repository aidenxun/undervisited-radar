# Undervisited Radar

Entry for [Undervisited Radar: Rank the Next Roblox Breakout](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4) on make.fun.

![bounty](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4.svg)
![rank](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/aidenxun/undervisited-radar/rank.svg)
![reward](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/aidenxun/undervisited-radar/reward.svg)

## What it does

`main.py` (Python 3.13, stdlib only) reads one Roblox snapshot and writes
the ranked list of at most 10 eligible games (under 25,000 total visits)
most likely to pass 100,000 visits within the next 30 days.

Per the kit's RULES.txt, entries read `/input/<id>.in` and write
`{"ranked": [...]}` to `/output/<id>.out`. If no `/input` directory is
present, the program reads one snapshot JSON from stdin and prints the
answer to stdout (the brief's example mode).

## How it ranks

1. **Spike-proof level.** Many games show one huge day then fade. The
   level is the median of the last 7 days' nonzero counts, so a spike
   day cannot move it.
2. **Steady growth, measured twice.** The log-linear slope over all 14
   days, plus the median day-to-day log difference (a steady grower has
   most daily diffs positive; a spiker has one huge diff and the rest
   ~0 or negative).
3. **Staying power.** Favorites share (`favorites / visits`) and
   average session length, which the rules say carry the signal.
4. **Coverage.** Median level divided by the daily rate the game still
   needs to reach 100,000 in 30 days.
5. **Dead-week detection.** When the established games' (25,000+
   visits) aggregate daily visits are drifting down (log slope below
   -0.0085 and last-3/first-3 ratio below 0.93), nothing breaks out
   that week, so the program outputs an empty list — which scores 1.0
   on such a week. Both signals must agree.

See `main.py` for the exact formula and the tuning notes, and
`REPORT.md` for the local test results.

## Local results

Tested on the kit's 13 public examples with the kit's own checker:
**52/100 dev points** (7 of 13 cases pass their bar), ~50 ms per case
against a 2,000 ms cap, deterministic output. Details in `REPORT.md`.
