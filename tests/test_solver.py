import itertools
import random
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import main as solver

ROOT = Path(__file__).resolve().parent.parent


def brute(capacity, pairs):
    best = 0
    for r in range(len(pairs) + 1):
        for combo in itertools.combinations(pairs, r):
            if sum(w for w, _ in combo) <= capacity:
                best = max(best, sum(v for _, v in combo))
    return best


def run_cli(text):
    proc = subprocess.run(
        [sys.executable, str(ROOT / "main.py")],
        input=text, capture_output=True, text=True, timeout=30,
    )
    assert proc.returncode == 0, proc.stderr
    return proc.stdout.strip()


class TestSolver(unittest.TestCase):
    def test_example(self):
        self.assertEqual(run_cli("4 10\n5 10\n4 40\n6 30\n3 50\n"), "90")

    def test_empty_and_trivial(self):
        self.assertEqual(run_cli(""), "0")
        self.assertEqual(run_cli("0 10\n"), "0")
        self.assertEqual(run_cli("1 5\n10 100\n"), "0")  # too heavy
        self.assertEqual(run_cli("2 5\n0 7\n5 10\n"), "17")  # zero weight

    def test_format_variants(self):
        expected = "90"
        self.assertEqual(run_cli("10 4\n5 10\n4 40\n6 30\n3 50\n"), expected)
        self.assertEqual(run_cli("10\n5 10\n4 40\n6 30\n3 50\n"), expected)
        self.assertEqual(run_cli("4 10\n5 4 6 3\n10 40 30 50\n"), expected)
        self.assertEqual(run_cli("10\n5 4 6 3\n10 40 30 50\n"), expected)
        self.assertEqual(
            run_cli('{"capacity": 10, "items": [[5,10],[4,40],[6,30],[3,50]]}'),
            expected,
        )

    def test_random_vs_brute(self):
        rng = random.Random(20261208)
        for trial in range(300):
            n = rng.randint(0, 16)
            cap = rng.randint(0, 60)
            pairs = [(rng.randint(0, 25), rng.randint(0, 40)) for _ in range(n)]
            self.assertEqual(
                solver.solve(cap, pairs), brute(cap, pairs),
                f"trial {trial}: cap={cap} pairs={pairs}",
            )

    def test_random_huge_capacity_vs_brute(self):
        # Forces meet-in-the-middle (capacity far too large for DP).
        rng = random.Random(7)
        for trial in range(60):
            n = rng.randint(0, 18)
            cap = rng.randint(10**9, 10**12)
            pairs = [(rng.randint(1, 10**11), rng.randint(1, 10**6))
                     for _ in range(n)]
            self.assertEqual(solver.solve(cap, pairs), brute(cap, pairs))

    def test_random_large_n_moderate_capacity(self):
        # DP path; cross-check with an independent DP written here.
        rng = random.Random(11)
        n, cap = 200, 500
        pairs = [(rng.randint(1, 50), rng.randint(1, 100)) for _ in range(n)]
        dp = [0] * (cap + 1)
        for w, v in pairs:
            for c in range(cap, w - 1, -1):
                dp[c] = max(dp[c], dp[c - w] + v)
        self.assertEqual(solver.solve(cap, pairs), dp[cap])


    def test_branch_and_bound_vs_sparse_dp(self):
        # n > 42 and capacity too large for the DP path -> branch-and-bound.
        # Cross-check against an independent sparse (dict) DP.
        rng = random.Random(99)
        for trial in range(8):
            n = 60
            pairs = [(rng.randint(1000, 9000), rng.randint(1, 10000))
                     for _ in range(n)]
            cap = sum(w for w, _ in pairs) // 2
            states = {0: 0}
            for w, v in pairs:
                for sw, sv in list(states.items()):
                    nw, nv = sw + w, sv + v
                    if nw <= cap and nv > states.get(nw, -1):
                        states[nw] = nv
                # Pareto-prune dominated states to keep the test fast.
                pruned = {}
                best_v = -1
                for sw in sorted(states):
                    if states[sw] > best_v:
                        pruned[sw] = states[sw]
                        best_v = states[sw]
                states = pruned
            self.assertEqual(solver.solve(cap, pairs), max(states.values()))

    def test_strongly_correlated_vs_sparse_dp(self):
        # value = weight + const: fractional bound is weak, so this exercises
        # the correlated-instance path (vectorised DP when numpy is present,
        # branch-and-bound otherwise). Either way the answer must be exact.
        rng = random.Random(4242)
        pairs = [(w := rng.randint(5000, 15000), w + 500) for _ in range(80)]
        cap = sum(w for w, _ in pairs) // 2
        states = {0: 0}
        for w, v in pairs:
            for sw, sv in list(states.items()):
                nw, nv = sw + w, sv + v
                if nw <= cap and nv > states.get(nw, -1):
                    states[nw] = nv
            pruned, best_v = {}, -1
            for sw in sorted(states):
                if states[sw] > best_v:
                    pruned[sw] = states[sw]
                    best_v = states[sw]
            states = pruned
        self.assertEqual(solver.solve(cap, pairs), max(states.values()))

    def test_all_items_fit(self):
        self.assertEqual(run_cli("3 100\n10 5\n20 7\n30 9\n"), "21")


if __name__ == "__main__":
    unittest.main()
