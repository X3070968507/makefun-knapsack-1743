# 0/1 Knapsack Blitz: Fastest Solver Wins

[![make.fun · u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313](https://make.fun/badge/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313.svg)](https://make.fun/bounty/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313?utm_source=github&utm_medium=readme&utm_campaign=u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313)
[![rank](https://make.fun/badge/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313/X3070968507/makefun-knapsack-1743/rank.svg)](https://make.fun/bounty/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313)
[![reward](https://make.fun/badge/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313/X3070968507/makefun-knapsack-1743/reward.svg)](https://make.fun/bounty/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313?utm_source=github&utm_medium=readme&utm_campaign=u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313)

A fast exact 0/1 knapsack solver in pure-stdlib Python (`main.py`, Python 3.13
compatible, no dependencies). It picks the algorithm that fits the instance:

- **DP by capacity** when capacity is moderate (`n * capacity` small); for
  strongly correlated instances (value tracks weight, where the fractional
  bound is weak) a vectorised numpy DP is used when numpy is available and
  the capacity DP is feasible — with a pure-stdlib fallback otherwise,
- **meet-in-the-middle** with Pareto pruning for `n <= 42` and huge capacity,
- **branch-and-bound** otherwise: items sorted by value/weight ratio,
  fractional-knapsack (LP) upper bound evaluated in O(log n) via prefix sums
  and bisect, and a greedy + 1-swap local-search incumbent computed first,
- **time-aware fallback**: if the search exceeds the soft time budget
  (`KNAPSACK_TIME_LIMIT` seconds, default 4.5), it returns the best feasible
  value found instead of being killed with no output.

Zero-weight positive-value items are always taken; non-positive-value and
over-capacity items are dropped up front.

## Input format

Primary format on stdin — first line `n capacity`, then `n` lines of
`weight value`:

```text
4 10
5 10
4 40
6 30
3 50
```

Output is one line: the maximum total value (`90` for the example above).

The parser also defensively accepts common variants, disambiguated by exact
token consumption and line structure:

- `capacity n` header instead of `n capacity`,
- a lone `capacity` followed by `weight value` pairs to end of input,
- `n capacity` (or lone capacity) followed by a weights line and a values line,
- `index weight value` triples after an `n capacity` header,
- JSON such as `{"capacity": 10, "items": [[5, 10], [4, 40]]}` or
  `{"capacity": 10, "weights": [...], "values": [...]}`.

## Run

```bash
printf '4 10\n5 10\n4 40\n6 30\n3 50\n' | python3 main.py
# 90
```

## Test

```bash
python3 -m unittest discover -s tests -v
```

Tests check the solver against brute-force enumeration on hundreds of random
small instances (including zero-weight and over-capacity items) and cover the
input-format variants above.

## License

MIT — see [LICENSE](LICENSE).

---
Built for the [make.fun bounty "0/1 Knapsack Blitz: Fastest Solver Wins"](https://make.fun/bounty/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313).
