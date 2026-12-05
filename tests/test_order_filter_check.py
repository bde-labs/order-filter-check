from __future__ import annotations

import os
import subprocess
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SAMPLES = os.path.join(ROOT, "samples")


def run_cli(rules_name, orders_name=None, extra_args=None):
    args = [sys.executable, "-B", "-m", "order_filter_check"]
    if extra_args is not None:
        args.extend(extra_args)
    else:
        args.extend(["--rules", os.path.join(SAMPLES, rules_name), "--orders", os.path.join(SAMPLES, orders_name)])
    proc = subprocess.run(args, cwd=ROOT, capture_output=True, text=True)
    return proc.returncode, proc.stdout, proc.stderr


def base_unknown():
    return "not-checked filter PERCENT_PRICE: ignored\n"


class OrderFilterCheckTests(unittest.TestCase):
    def test_clean_exits_0(self):
        code, out, err = run_cli("rules-base.json", "orders-clean.csv")
        self.assertEqual(code, 0)
        self.assertEqual(err, "")
        self.assertEqual(out, base_unknown())

    def test_price_min(self):
        code, out, err = run_cli("rules-base.json", "orders-price-min.csv")
        self.assertEqual(code, 1)
        self.assertEqual(err, "")
        self.assertEqual(out, base_unknown() + "price-filter order pmin: minPrice\n")

    def test_price_max(self):
        code, out, err = run_cli("rules-base.json", "orders-price-max.csv")
        self.assertEqual(code, 1)
        self.assertEqual(err, "")
        self.assertEqual(out, base_unknown() + "price-filter order pmax: maxPrice\n")

    def test_price_grid(self):
        code, out, err = run_cli("rules-base.json", "orders-price-grid.csv")
        self.assertEqual(code, 1)
        self.assertEqual(err, "")
        self.assertEqual(out, base_unknown() + "price-filter order pgrid: tickSize\n")

    def test_qty_min(self):
        code, out, err = run_cli("rules-base.json", "orders-qty-min.csv")
        self.assertEqual(code, 1)
        self.assertEqual(err, "")
        self.assertEqual(out, base_unknown() + "lot-size order qmin: minQty\n")

    def test_qty_max(self):
        code, out, err = run_cli("rules-base.json", "orders-qty-max.csv")
        self.assertEqual(code, 1)
        self.assertEqual(err, "")
        self.assertEqual(out, base_unknown() + "lot-size order qmax: maxQty\n")

    def test_qty_grid(self):
        code, out, err = run_cli("rules-base.json", "orders-qty-grid.csv")
        self.assertEqual(code, 1)
        self.assertEqual(err, "")
        self.assertEqual(out, base_unknown() + "lot-size order qgrid: stepSize\n")

    def test_notional_low(self):
        code, out, err = run_cli("rules-base.json", "orders-notional-low.csv")
        self.assertEqual(code, 1)
        self.assertEqual(err, "")
        self.assertEqual(out, base_unknown() + "notional order nlow: minNotional\n")

    def test_notional_high(self):
        code, out, err = run_cli("rules-base.json", "orders-notional-high.csv")
        self.assertEqual(code, 1)
        self.assertEqual(err, "")
        self.assertEqual(out, base_unknown() + "notional order nhigh: maxNotional\n")

    def test_market_lot_and_notional_not_checked(self):
        code, out, err = run_cli("rules-base.json", "orders-market.csv")
        self.assertEqual(code, 0)
        self.assertEqual(err, "")
        self.assertEqual(out, base_unknown() + "not-checked order m1: notional\n")

    def test_number_format_exponent(self):
        code, out, err = run_cli("rules-base.json", "orders-exponent.csv")
        self.assertEqual(code, 1)
        self.assertEqual(err, "")
        self.assertEqual(out, base_unknown() + "number-format order exp: quantity\n")

    def test_number_format_sign(self):
        code, out, err = run_cli("rules-base.json", "orders-sign.csv")
        self.assertEqual(code, 1)
        self.assertEqual(err, "")
        self.assertEqual(out, base_unknown() + "number-format order sgn: quantity\n")

    def test_unknown_symbol(self):
        code, out, err = run_cli("rules-base.json", "orders-unknown-symbol.csv")
        self.assertEqual(code, 1)
        self.assertEqual(err, "")
        self.assertEqual(out, base_unknown() + "number-format order unk: unknown-symbol\n")

    def test_disabled_tick_size(self):
        code, out, err = run_cli("rules-disabled.json", "orders-price-grid.csv")
        self.assertEqual(code, 0)
        self.assertEqual(err, "")
        self.assertEqual(out, "")
        self.assertNotIn("tickSize", out)
        self.assertNotIn("price-filter", out)

    def test_step_change_before_after(self):
        before = run_cli("rules-base.json", "orders-step-change.csv")
        after = run_cli("rules-after.json", "orders-step-change.csv")
        self.assertEqual(before[0], 0)
        self.assertEqual(before[1], base_unknown())
        self.assertEqual(before[2], "")
        self.assertEqual(after[0], 1)
        self.assertEqual(after[2], "")
        self.assertEqual(after[1], base_unknown() + "lot-size order step: stepSize\n")

    def test_malformed_snapshot_exits_2(self):
        code, out, err = run_cli("rules-malformed.json", "orders-clean.csv")
        self.assertEqual(code, 2)
        self.assertEqual(out, "")
        self.assertTrue(err.startswith("error:"))

    def test_bad_header_exits_2(self):
        code, out, err = run_cli("rules-base.json", "orders-bad-header.csv")
        self.assertEqual(code, 2)
        self.assertEqual(out, "")
        self.assertEqual(err, "error: unexpected header\n")

    def test_min_notional_on_bbbzzz(self):
        code, out, err = run_cli("rules-base.json", "orders-min-notional-low.csv")
        self.assertEqual(code, 1)
        self.assertEqual(err, "")
        self.assertEqual(out, base_unknown() + "notional order mnlow: minNotional\n")
        self.assertNotIn("maxNotional", out)

    def test_missing_flags_exit_2(self):
        code, out, err = run_cli(None, extra_args=[])
        self.assertEqual(code, 2)
        self.assertEqual(out, "")
        self.assertEqual(err, "error: expected --rules FILE --orders FILE\n")


if __name__ == "__main__":
    unittest.main()
