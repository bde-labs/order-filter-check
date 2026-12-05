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


    def test_notional_exact_precision_beyond_default_context(self):
        rules = (
            '{"symbols":[{"symbol":"PRE","filters":['
            '{"filterType":"MIN_NOTIONAL","minNotional":"1"}'
            ']}]}'
        )
        orders = (
            "id,symbol,side,type,price,quantity\n"
            "low,PRE,BUY,LIMIT,1.000000000000001,0.999999999999999\n"
        )
        from order_filter_check.cli import run
        code, out, err = run(rules, orders)
        self.assertEqual(code, 1)
        self.assertEqual(err, "")
        self.assertEqual(out, "notional order low: minNotional\n")

        rules_max = (
            '{"symbols":[{"symbol":"PRE","filters":['
            '{"filterType":"NOTIONAL","minNotional":"0","maxNotional":"1"}'
            ']}]}'
        )
        orders_high = (
            "id,symbol,side,type,price,quantity\n"
            "high,PRE,BUY,LIMIT,1.000000000000001,1.000000000000001\n"
        )
        code, out, err = run(rules_max, orders_high)
        self.assertEqual(code, 1)
        self.assertEqual(err, "")
        self.assertEqual(out, "notional order high: maxNotional\n")

    def test_grid_check_large_decimal_does_not_abort(self):
        from order_filter_check.cli import run
        with open(os.path.join(SAMPLES, "rules-base.json"), encoding="utf-8") as fh:
            rules = fh.read()
        big_price = "1" + ("0" * 29)
        orders = (
            "id,symbol,side,type,price,quantity\n"
            f"huge,AAAZZZ,BUY,LIMIT,{big_price},2\n"
            f"offgrid,AAAZZZ,BUY,LIMIT,{big_price}.005,2\n"
        )
        code, out, err = run(rules, orders)
        self.assertEqual(code, 1)
        self.assertEqual(err, "")
        self.assertIn("price-filter order huge: maxPrice\n", out)
        self.assertNotIn("price-filter order huge: tickSize\n", out)
        self.assertIn("price-filter order offgrid: tickSize\n", out)

    def test_malformed_csv_quoting_and_oversized_field_exit_2(self):
        from order_filter_check.cli import run
        with open(os.path.join(SAMPLES, "rules-base.json"), encoding="utf-8") as fh:
            rules = fh.read()
        for bad_csv in (
            'id,symbol,side,type,price,quantity\n1,AAAZZZ,BUY,LIMIT,10.00,"2.000',
            'id,symbol,side,type,price,quantity\n1,AAAZZZ,BUY,LIMIT,10.00,"2.000"x\n',
            "id,symbol,side,type,price,quantity\n" + ("x" * 140000) + ",AAAZZZ,BUY,LIMIT,10.00,2\n",
        ):
            with self.subTest(bad_csv=bad_csv[:60]):
                code, out, err = run(rules, bad_csv)
                self.assertEqual(code, 2)
                self.assertEqual(out, "")
                self.assertEqual(err, "error: malformed CSV\n")

    def test_market_order_enforces_both_lot_size_and_market_lot_size(self):
        from order_filter_check.cli import run
        with open(os.path.join(SAMPLES, "rules-base.json"), encoding="utf-8") as fh:
            rules = fh.read()
        # AAAZZZ has LOT_SIZE (minQty 1.000, maxQty 100.000, stepSize 0.001)
        # and MARKET_LOT_SIZE (minQty 0.01, maxQty 50.000, stepSize 0.01).
        orders = (
            "id,symbol,side,type,price,quantity\n"
            "below_lot,AAAZZZ,BUY,MARKET,,0.50\n"
            "above_mkt,AAAZZZ,BUY,MARKET,,60.00\n"
            "off_mkt_step,AAAZZZ,BUY,MARKET,,1.005\n"
            "below_both,AAAZZZ,BUY,MARKET,,0.005\n"
        )
        code, out, err = run(rules, orders)
        self.assertEqual(code, 1)
        self.assertEqual(err, "")
        self.assertEqual(
            out,
            base_unknown()
            + "lot-size order below_lot: minQty\n"
            + "not-checked order below_lot: notional\n"
            + "lot-size order above_mkt: maxQty\n"
            + "not-checked order above_mkt: notional\n"
            + "lot-size order off_mkt_step: stepSize\n"
            + "not-checked order off_mkt_step: notional\n"
            + "lot-size order below_both: minQty\n"
            + "lot-size order below_both: stepSize\n"
            + "not-checked order below_both: notional\n",
        )

    def test_limit_order_enforces_both_notional_and_min_notional(self):
        from order_filter_check.cli import run
        rules = (
            '{"symbols":[{"symbol":"BOTH","filters":['
            '{"filterType":"NOTIONAL","minNotional":"1","maxNotional":"100"},'
            '{"filterType":"MIN_NOTIONAL","minNotional":"10"}'
            ']}]}'
        )
        orders = (
            "id,symbol,side,type,price,quantity\n"
            "violates_min_only,BOTH,BUY,LIMIT,5,1\n"
            "violates_both_min,BOTH,BUY,LIMIT,0.5,1\n"
            "violates_max,BOTH,BUY,LIMIT,150,1\n"
            "ok,BOTH,BUY,LIMIT,10,1\n"
        )
        code, out, err = run(rules, orders)
        self.assertEqual(code, 1)
        self.assertEqual(err, "")
        self.assertEqual(
            out,
            "notional order violates_min_only: minNotional\n"
            "notional order violates_both_min: minNotional\n"
            "notional order violates_max: maxNotional\n",
        )

    def test_non_ascii_digits_rejected_as_number_format(self):
        from order_filter_check.cli import run
        with open(os.path.join(SAMPLES, "rules-base.json"), encoding="utf-8") as fh:
            rules = fh.read()
        orders = (
            "id,symbol,side,type,price,quantity\n"
            "fw,AAAZZZ,BUY,LIMIT,\uff11\uff10.\uff10\uff10,\uff12.\uff10\uff10\uff10\n"
            "ar,AAAZZZ,BUY,LIMIT,\u0661\u0660.\u0660\u0660,\u0662.\u0660\u0660\u0660\n"
        )
        code, out, err = run(rules, orders)
        self.assertEqual(code, 1)
        self.assertEqual(err, "")
        self.assertEqual(
            out,
            base_unknown()
            + "number-format order fw: price\n"
            + "number-format order fw: quantity\n"
            + "number-format order ar: price\n"
            + "number-format order ar: quantity\n",
        )

        bad_rules = (
            '{"symbols":[{"symbol":"AAAZZZ","filters":['
            '{"filterType":"PRICE_FILTER","minPrice":"\uff11.\uff10\uff10","maxPrice":"100.00","tickSize":"0.01"}'
            ']}]}'
        )
        clean_orders = "id,symbol,side,type,price,quantity\nok,AAAZZZ,BUY,LIMIT,10.00,2.000\n"
        code, out, err = run(bad_rules, clean_orders)
        self.assertEqual(code, 2)
        self.assertEqual(out, "")
        self.assertEqual(err, "error: snapshot field minPrice is not a decimal string\n")

    def test_snapshot_numeric_conversion_failures_exit_2(self):
        from order_filter_check.cli import run
        clean_orders = "id,symbol,side,type,price,quantity\nok,AAAZZZ,BUY,LIMIT,10.00,2.000\n"
        cases = [("oversized_exp", '{"meta":1e9999999999999999999,"symbols":[]}')]
        int_limit = getattr(sys, "get_int_max_str_digits", lambda: 0)()
        if int_limit > 0:
            cases.append(("oversized_int", '{"meta":' + ("9" * (int_limit + 10)) + ',"symbols":[]}'))
        for label, bad_rules in cases:
            with self.subTest(case=label):
                code, out, err = run(bad_rules, clean_orders)
                self.assertEqual(code, 2)
                self.assertEqual(out, "")
                self.assertEqual(err, "error: snapshot is not valid JSON\n")


if __name__ == "__main__":
    unittest.main()
