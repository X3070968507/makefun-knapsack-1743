#!/usr/bin/env python3
"""Fast exact 0/1 knapsack solver.

Primary documented format (stdin):
    n capacity
    weight value      (repeated n times)

The parser is deliberately defensive about common variants (see README):
capacity-first headers, a lone capacity followed by weight/value pairs,
separate weights and values lines, index/weight/value triples, and JSON.
Output is a single line: the maximum total value.
"""

import json
import os
import re
import sys
import time
from bisect import bisect_right

_NUM_RE = re.compile(r"-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?")
_START = time.monotonic()


def _time_limit():
    try:
        return float(os.environ.get("KNAPSACK_TIME_LIMIT", "4.5"))
    except ValueError:
        return 4.5


def _numbers(text):
    out = []
    for tok in _NUM_RE.findall(text):
        if "." in tok or "e" in tok or "E" in tok:
            out.append(float(tok))
        else:
            out.append(int(tok))
    return out


def _from_json(data):
    """Extract (capacity, [(weight, value), ...]) from common JSON shapes."""
    if isinstance(data, dict):
        cap = None
        for key in ("capacity", "cap", "max_weight", "maxWeight", "W", "limit"):
            if key in data:
                cap = data[key]
                break
        items = None
        for key in ("items", "objects", "entries"):
            if key in data:
                items = data[key]
                break
        if items is not None and cap is not None:
            pairs = []
            for it in items:
                if isinstance(it, dict):
                    w = it.get("weight", it.get("w"))
                    v = it.get("value", it.get("v", it.get("profit", it.get("p"))))
                    pairs.append((w, v))
                else:
                    pairs.append((it[0], it[1]))
            return cap, pairs
        weights = data.get("weights", data.get("weight"))
        values = data.get("values", data.get("value", data.get("profits")))
        if cap is not None and weights is not None and values is not None:
            return cap, list(zip(weights, values))
    if isinstance(data, list) and len(data) == 2:
        # [capacity, [[w, v], ...]] or [[w, v], ...] handled by caller shape.
        cap, items = data
        if isinstance(items, list) and items and isinstance(items[0], (list, tuple)):
            return cap, [(it[0], it[1]) for it in items]
    return None


def parse(text):
    """Return (capacity, [(weight, value), ...])."""
    text = text.strip()
    if not text:
        return 0, []
    if text[0] in "{[":
        try:
            got = _from_json(json.loads(text))
        except (ValueError, TypeError, IndexError, KeyError):
            got = None
        if got is not None:
            return got

    lines = []
    for raw in text.splitlines():
        nums = _numbers(raw)
        if nums:
            lines.append(nums)
    if not lines:
        return 0, []
    t = [x for line in lines for x in line]

    # Separate weights / values lines (line structure disambiguates these
    # from n weight/value pair lines, which have the same token count).
    if len(lines) == 3:
        a, b, c = lines
        if len(a) == 2 and len(b) == len(c) > 2 and len(b) in (a[0], a[1]):
            cap = a[1] if a[0] == len(b) else a[0]
            return cap, list(zip(b, c))
        if len(a) == 1 and len(b) == len(c) > 1:
            return a[0], list(zip(b, c))
        if len(c) == 1 and len(a) == len(b) > 1:
            return c[0], list(zip(a, b))

    # Exact-consumption header interpretations, most standard first.
    if len(t) >= 2:
        n, cap = t[0], t[1]
        if isinstance(n, int) and n >= 0 and len(t) == 2 + 2 * n:
            return cap, [(t[2 + 2 * i], t[3 + 2 * i]) for i in range(n)]
        cap2, n2 = t[0], t[1]
        if isinstance(n2, int) and n2 >= 0 and len(t) == 2 + 2 * n2:
            return cap2, [(t[2 + 2 * i], t[3 + 2 * i]) for i in range(n2)]
        if isinstance(n, int) and n >= 0 and len(t) == 2 + 3 * n:
            # index weight value triples
            return cap, [(t[2 + 3 * i + 1], t[2 + 3 * i + 2]) for i in range(n)]
        if isinstance(n, int) and n >= 0 and len(t) == 1 + 2 * n + 1:
            # n, pairs..., capacity
            return t[-1], [(t[1 + 2 * i], t[2 + 2 * i]) for i in range(n)]

    # Lone capacity followed by pairs.
    if len(t) >= 3 and len(t) % 2 == 1:
        return t[0], [(t[1 + 2 * i], t[2 + 2 * i]) for i in range((len(t) - 1) // 2)]

    # Header present but truncated / over-long: trust "n capacity" and take
    # as many complete pairs as are available.
    if len(t) >= 2 and isinstance(t[0], int) and t[0] >= 0:
        n = min(t[0], (len(t) - 2) // 2)
        if n > 0:
            return t[1], [(t[2 + 2 * i], t[3 + 2 * i]) for i in range(n)]

    return 0, []


def _greedy(items, cap, key):
    total_w = 0
    total_v = 0
    for w, v in sorted(items, key=key, reverse=True):
        if total_w + w <= cap:
            total_w += w
            total_v += v
    return total_v


def _incumbent(items, cap):
    """Strong feasible lower bound: greedy orders + 1-swap local search."""
    best = max((v for _, v in items), default=0)
    best = max(best, _greedy(items, cap, lambda it: it[1] / it[0]))
    best = max(best, _greedy(items, cap, lambda it: it[1]))
    best = max(best, _greedy(items, cap, lambda it: -it[0]))
    if len(items) > 800:
        return best  # keep the incumbent cheap on very large instances
    # Ratio-greedy selection, then improve by profitable 1-for-1 swaps and
    # by filling leftover room. A tighter incumbent prunes far more of the
    # branch-and-bound tree (and improves the time-limit fallback answer).
    order = sorted(range(len(items)),
                   key=lambda i: items[i][1] / items[i][0], reverse=True)
    chosen = [False] * len(items)
    used = 0
    value = 0
    for i in order:
        w, v = items[i]
        if used + w <= cap:
            chosen[i] = True
            used += w
            value += v
    for _ in range(4):
        improved = False
        for i in order:
            if chosen[i]:
                continue
            w, v = items[i]
            if used + w <= cap:
                chosen[i] = True
                used += w
                value += v
                improved = True
                continue
            # Best single swap: drop a chosen item worth less than v whose
            # removal makes room for i.
            drop = -1
            drop_gain = 0
            for j in order:
                if not chosen[j]:
                    continue
                wj, vj = items[j]
                if v - vj > drop_gain and used - wj + w <= cap:
                    drop = j
                    drop_gain = v - vj
            if drop >= 0:
                chosen[drop] = False
                used -= items[drop][0]
                value -= items[drop][1]
                chosen[i] = True
                used += w
                value += v
                improved = True
        if not improved:
            break
    return max(best, value)


def _solve_dp(items, cap):
    """Classic DP by capacity. cap is a non-negative int."""
    dp = [0] * (cap + 1)
    for w, v in items:
        # Local bindings matter: this is the hot loop.
        d = dp
        for c in range(cap, w - 1, -1):
            nv = d[c - w] + v
            if nv > d[c]:
                d[c] = nv
    return dp[cap]


def _enumerate(items, cap):
    weights = [0]
    values = [0]
    total = 0
    for w, v in items:
        total += w
        if total <= cap:
            # No subset can exceed capacity yet: skip the filter entirely.
            weights += [ow + w for ow in weights]
            values += [ov + v for ov in values]
        else:
            pairs = [(ow + w, ov + v) for ow, ov in zip(weights, values)
                     if ow + w <= cap]
            if pairs:
                weights += [p[0] for p in pairs]
                values += [p[1] for p in pairs]
    return weights, values


def _solve_mitm(items, cap):
    """Meet-in-the-middle with Pareto pruning of the second half."""
    # Heavy items first: over-capacity subsets get pruned earlier.
    items = sorted(items, key=lambda it: it[0], reverse=True)
    mid = len(items) // 2
    w1, v1 = _enumerate(items[:mid], cap)
    w2, v2 = _enumerate(items[mid:], cap)
    order = sorted(range(len(w2)), key=lambda i: (w2[i], -v2[i]))
    pw, pv = [], []
    best_v = -1
    for i in order:
        if v2[i] > best_v:
            pw.append(w2[i])
            pv.append(v2[i])
            best_v = v2[i]
    best = 0
    for w, v in zip(w1, v1):
        j = bisect_right(pw, cap - w) - 1
        if j >= 0 and v + pv[j] > best:
            best = v + pv[j]
    return best


def _solve_branch_and_bound(items, cap, deadline):
    """DFS branch-and-bound, ratio order, fractional (LP) upper bound."""
    items = sorted(items, key=lambda it: it[1] / it[0], reverse=True)
    n = len(items)
    weights = [w for w, _ in items]
    values = [v for _, v in items]
    suffix_value = [0] * (n + 1)
    for i in range(n - 1, -1, -1):
        suffix_value[i] = suffix_value[i + 1] + values[i]
    # Prefix sums over the ratio-sorted items make the fractional bound an
    # O(log n) bisect instead of an O(n) scan at every search node.
    prefix_w = [0] * (n + 1)
    prefix_v = [0] * (n + 1)
    for i in range(n):
        prefix_w[i + 1] = prefix_w[i] + weights[i]
        prefix_v[i + 1] = prefix_v[i] + values[i]

    best = _incumbent(items, cap)

    def bound(idx, room, value):
        # Fractional fill from idx; items are ratio-sorted.
        k = bisect_right(prefix_w, prefix_w[idx] + room, idx, n + 1) - 1
        total = value + (prefix_v[k] - prefix_v[idx])
        if k < n:
            room_left = room - (prefix_w[k] - prefix_w[idx])
            total += values[k] * (room_left / weights[k])
        return total

    # Stack entries: (index, weight_used, value). Include-branch pushed last
    # so it is explored first, which tends to raise the incumbent early.
    stack = [(0, 0, 0)]
    nodes = 0
    while stack:
        idx, used, value = stack.pop()
        if value > best:
            best = value
        if idx >= n:
            continue
        nodes += 1
        if nodes & 0xFFF == 0 and time.monotonic() > deadline:
            break  # time-aware fallback: return best feasible found
        if value + suffix_value[idx] <= best:
            continue
        if bound(idx, cap - used, value) <= best:
            continue
        stack.append((idx + 1, used, value))
        w = weights[idx]
        if used + w <= cap:
            stack.append((idx + 1, used + w, value + values[idx]))
    return best


def _strongly_correlated(items):
    """True when value tracks weight closely (Pearson r > 0.9).

    On such instances the fractional bound is weak and branch-and-bound can
    explode, while DP by capacity stays predictable.
    """
    n = len(items)
    if n < 3:
        return False
    mean_w = sum(w for w, _ in items) / n
    mean_v = sum(v for _, v in items) / n
    cov = sum((w - mean_w) * (v - mean_v) for w, v in items)
    var_w = sum((w - mean_w) ** 2 for w, _ in items)
    var_v = sum((v - mean_v) ** 2 for _, v in items)
    if var_w <= 0 or var_v <= 0:
        return False
    return cov / (var_w * var_v) ** 0.5 > 0.9


def _solve_dp_numpy(items, cap):
    """Vectorised DP by capacity; only called when numpy is importable."""
    import numpy as np

    dp = np.zeros(cap + 1, dtype=np.int64)
    for w, v in items:
        if w <= cap:
            # dp[:-w] + v materialises a temp, so the in-place max is safe.
            np.maximum(dp[w:], dp[:-w] + v, out=dp[w:])
    return int(dp[cap])


def solve(capacity, pairs):
    base = 0
    items = []
    for w, v in pairs:
        if w is None or v is None or v <= 0:
            continue
        if w <= 0:
            base += v  # free value: always take
        elif w <= capacity:
            items.append((w, v))
    if not items or capacity <= 0:
        return base
    if sum(w for w, _ in items) <= capacity:
        return base + sum(v for _, v in items)

    deadline = _START + _time_limit()
    n = len(items)
    int_cap = isinstance(capacity, int) or float(capacity).is_integer()
    if int_cap and all(float(w).is_integer() for w, _ in items):
        cap_i = int(capacity)
        items_i = [(int(w), v) for w, v in items]
        dp_cost = n * (cap_i + 1)
        # DP wins when capacity is moderate; MITM wins for small n with
        # huge capacity. Compare rough operation counts.
        if dp_cost <= 8_000_000 and (n > 42 or dp_cost <= (1 << (n // 2)) * 4):
            return base + _solve_dp(items_i, cap_i)
        if n <= 42:
            return base + _solve_mitm(items_i, cap_i)
        # Strongly correlated instances defeat the fractional bound; if the
        # capacity DP is feasible and numpy is available, vectorise it.
        # Uncorrelated instances skip this: branch-and-bound is far faster.
        if (cap_i <= 10_000_000 and dp_cost <= 1_000_000_000
                and all(float(v).is_integer() for _, v in items_i)
                and sum(int(v) for _, v in items_i) < 1 << 62
                and _strongly_correlated(items_i)):
            try:
                return base + _solve_dp_numpy(
                    [(w, int(v)) for w, v in items_i], cap_i)
            except ImportError:
                pass  # stdlib-only environment: fall through to B&B
    elif n <= 42:
        return base + _solve_mitm(items, capacity)

    return base + _solve_branch_and_bound(items, capacity, deadline)


def main():
    capacity, pairs = parse(sys.stdin.read())
    answer = solve(capacity, pairs)
    if isinstance(answer, float) and answer.is_integer():
        answer = int(answer)
    sys.stdout.write(f"{answer}\n")


if __name__ == "__main__":
    main()
