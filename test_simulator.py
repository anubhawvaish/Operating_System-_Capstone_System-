"""
Test cases for the Dynamic Memory Allocation Simulator.

Run with:   python -m unittest test_simulator -v
"""

import unittest

from simulator import (InputError, best_strategy, parse_sizes, run_all,
                       simulate, validate_sizes)

BLOCKS = [100, 500, 200, 300, 600]
PROCS = [212, 417, 112, 426]


def blocks_used(result):
    return [p.block for p in result.placements]


class NormalCases(unittest.TestCase):
    """Textbook example - expected answers worked out by hand."""

    def test_first_fit(self):
        r = simulate(BLOCKS, PROCS, "First Fit")
        self.assertEqual(blocks_used(r), [2, 5, 2, None])
        self.assertEqual(r.avail, [100, 176, 200, 300, 183])

    def test_best_fit(self):
        r = simulate(BLOCKS, PROCS, "Best Fit")
        self.assertEqual(blocks_used(r), [4, 2, 3, 5])
        self.assertEqual(r.metrics["unallocated"], 0)

    def test_worst_fit(self):
        r = simulate(BLOCKS, PROCS, "Worst Fit")
        self.assertEqual(blocks_used(r), [5, 2, 5, None])

    def test_external_fragmentation_detected(self):
        # P4 (426) fails although 959 units are free in total
        r = simulate(BLOCKS, PROCS, "First Fit")
        self.assertEqual(r.metrics["free_total"], 959)
        self.assertEqual(r.metrics["external_frag"], 959)

    def test_best_fit_wins_on_sample(self):
        self.assertEqual(best_strategy(run_all(BLOCKS, PROCS)).strategy, "Best Fit")

    def test_fixed_partition_internal_fragmentation(self):
        r = simulate(BLOCKS, PROCS, "Best Fit", mode="fixed")
        # waste: 300-212 + 500-417 + 200-112 + 600-426 = 88+83+88+174
        self.assertEqual(r.metrics["internal_frag"], 433)
        self.assertEqual(r.metrics["external_frag"], 0)


class BoundaryCases(unittest.TestCase):
    def test_exact_fit(self):
        for s in ("First Fit", "Best Fit", "Worst Fit"):
            r = simulate([100], [100], s)
            self.assertEqual(r.metrics["unallocated"], 0)
            self.assertEqual(r.avail, [0])

    def test_process_larger_than_every_block(self):
        r = simulate([50, 60], [200], "First Fit")
        self.assertEqual(blocks_used(r), [None])
        # not enough memory in total -> NOT external fragmentation
        self.assertEqual(r.metrics["external_frag"], 0)

    def test_enough_total_but_no_single_hole(self):
        r = simulate([50, 60], [100], "First Fit")
        self.assertEqual(blocks_used(r), [None])
        # 110 free in total but split into holes -> external fragmentation
        self.assertEqual(r.metrics["external_frag"], 110)

    def test_single_block_single_process(self):
        r = simulate([10], [1], "Worst Fit")
        self.assertEqual(r.avail, [9])

    def test_all_memory_consumed(self):
        r = simulate([100, 100], [100, 100], "Best Fit")
        self.assertEqual(r.metrics["utilization"], 100.0)
        self.assertEqual(r.metrics["free_total"], 0)

    def test_best_fit_tie_picks_first(self):
        r = simulate([200, 200], [150], "Best Fit")
        self.assertEqual(blocks_used(r), [1])

    def test_worst_fit_tie_picks_first(self):
        r = simulate([300, 300], [150], "Worst Fit")
        self.assertEqual(blocks_used(r), [1])

    def test_fixed_mode_block_is_used_once(self):
        r = simulate([500], [100, 100], "First Fit", mode="fixed")
        self.assertEqual(blocks_used(r), [1, None])


class InvalidInput(unittest.TestCase):
    def test_empty_text(self):
        with self.assertRaises(InputError):
            parse_sizes("   ", "Blocks")

    def test_non_numeric(self):
        with self.assertRaises(InputError):
            parse_sizes("100 abc 200", "Blocks")

    def test_decimal_number(self):
        with self.assertRaises(InputError):
            parse_sizes("10.5", "Blocks")

    def test_negative(self):
        with self.assertRaises(InputError):
            parse_sizes("100 -5", "Blocks")

    def test_zero(self):
        with self.assertRaises(InputError):
            parse_sizes("0", "Processes")

    def test_too_many_items(self):
        with self.assertRaises(InputError):
            parse_sizes(" ".join(["1"] * 25), "Blocks")

    def test_too_large(self):
        with self.assertRaises(InputError):
            parse_sizes("99999999", "Blocks")

    def test_comma_separated_is_accepted(self):
        self.assertEqual(parse_sizes("100, 200,300", "Blocks"), [100, 200, 300])

    def test_validate_rejects_empty_list(self):
        with self.assertRaises(InputError):
            validate_sizes([], "Blocks")

    def test_unknown_strategy(self):
        with self.assertRaises(ValueError):
            simulate([10], [5], "Next Fit")

    def test_unknown_mode(self):
        with self.assertRaises(ValueError):
            simulate([10], [5], "First Fit", mode="paged")


if __name__ == "__main__":
    unittest.main()
