from __future__ import annotations

import csv
import io
import json
import os
import re
import stat
import sys
from decimal import Decimal, InvalidOperation, MAX_EMAX, MAX_PREC, localcontext
from typing import Dict, List, Optional, Sequence, Tuple

MAX_BYTES = 1048576
NUMBER_RE = re.compile(r"^[0-9]+(\.[0-9]+)?$")
HEADER = ["id", "symbol", "side", "type", "price", "quantity"]
CHECK_ORDER = {
    "number-format": 0,
    "price-filter": 1,
    "lot-size": 2,
    "notional": 3,
    "not-checked": 4,
}
UNDERSTOOD = {
    "PRICE_FILTER": ("minPrice", "maxPrice", "tickSize"),
    "LOT_SIZE": ("minQty", "maxQty", "stepSize"),
    "MARKET_LOT_SIZE": ("minQty", "maxQty", "stepSize"),
    "NOTIONAL": ("minNotional", "maxNotional"),
    "MIN_NOTIONAL": ("minNotional",),
}


def _error(message: str) -> int:
    sys.stderr.write("error: " + message + "\n")
    return 2


def _parse_args(argv: Sequence[str]) -> Tuple[Optional[str], Optional[str], Optional[str]]:
    if len(argv) != 4:
        return None, None, "expected --rules FILE --orders FILE"
    rules_path = None
    orders_path = None
    i = 0
    while i < 4:
        flag = argv[i]
        if i + 1 >= 4:
            return None, None, "expected --rules FILE --orders FILE"
        value = argv[i + 1]
        if value.startswith("-"):
            return None, None, "expected --rules FILE --orders FILE"
        if flag == "--rules":
            if rules_path is not None:
                return None, None, "expected --rules FILE --orders FILE"
            rules_path = value
        elif flag == "--orders":
            if orders_path is not None:
                return None, None, "expected --rules FILE --orders FILE"
            orders_path = value
        else:
            return None, None, "expected --rules FILE --orders FILE"
        i += 2
    if rules_path is None or orders_path is None:
        return None, None, "expected --rules FILE --orders FILE"
    return rules_path, orders_path, None


def _read_file(path: str, label: str) -> Tuple[Optional[str], Optional[str]]:
    try:
        if not stat.S_ISREG(os.stat(path).st_mode):
            return None, "not a file"
        with open(path, "rb") as handle:
            if not stat.S_ISREG(os.fstat(handle.fileno()).st_mode):
                return None, "not a file"
            data = handle.read(MAX_BYTES + 1)
    except FileNotFoundError:
        return None, "missing %s file" % label
    except IsADirectoryError:
        return None, "not a file"
    except OSError:
        return None, "unreadable %s file" % label
    if len(data) > MAX_BYTES:
        return None, "%s file is too large" % label
    try:
        return data.decode("utf-8"), None
    except UnicodeDecodeError:
        return None, "%s file is not UTF-8" % label


def _dec(text: str) -> Decimal:
    return Decimal(text)


def _disabled(text: str) -> bool:
    return _dec(text).is_zero()


def _on_grid(value: Decimal, step_text: str) -> bool:
    if value.is_zero():
        return True
    step = _dec(step_text)
    if value < step:
        return False
    v_exp = value.as_tuple().exponent
    s_exp = step.as_tuple().exponent
    assert isinstance(v_exp, int) and isinstance(s_exp, int)
    span = max(value.adjusted(), step.adjusted()) - min(v_exp, s_exp) + 2
    emax = min(MAX_EMAX, max(999999, abs(value.adjusted()) + abs(step.adjusted()) + 10))
    with localcontext() as ctx:
        ctx.prec = min(MAX_PREC, max(28, span))
        ctx.Emax = emax
        ctx.Emin = -emax
        return (value % step).is_zero()


def _exact_product(left: Decimal, right: Decimal) -> Decimal:
    digits = len(left.as_tuple().digits) + len(right.as_tuple().digits) + 2
    emax = min(MAX_EMAX, max(999999, abs(left.adjusted()) + abs(right.adjusted()) + 10))
    with localcontext() as ctx:
        ctx.prec = min(MAX_PREC, max(28, digits))
        ctx.Emax = emax
        ctx.Emin = -emax
        return left * right


def _load_snapshot(text: str) -> Tuple[Optional[dict], List[str], Optional[str]]:
    try:
        payload = json.loads(text, parse_float=Decimal, parse_constant=Decimal)
    except (ValueError, InvalidOperation, RecursionError):
        return None, [], "snapshot is not valid JSON"
    if not isinstance(payload, dict) or not isinstance(payload.get("symbols"), list):
        return None, [], "snapshot is missing a symbols list"
    symbols: Dict[str, dict] = {}
    unknown = set()
    for item in payload["symbols"]:
        if not isinstance(item, dict):
            return None, [], "snapshot symbol is not an object"
        name = item.get("symbol")
        filters = item.get("filters")
        if not isinstance(name, str) or name == "":
            return None, [], "snapshot symbol is missing"
        if not isinstance(filters, list):
            return None, [], "snapshot filters is not a list"
        if name in symbols:
            return None, [], "duplicate symbol"
        by_type: Dict[str, dict] = {}
        for filt in filters:
            if not isinstance(filt, dict) or not isinstance(filt.get("filterType"), str):
                return None, [], "snapshot filter is not understood"
            ftype = filt["filterType"]
            if ftype not in UNDERSTOOD:
                unknown.add(ftype)
                continue
            if ftype in by_type:
                return None, [], "duplicate filter"
            fields = {}
            for key in UNDERSTOOD[ftype]:
                value = filt.get(key)
                if not isinstance(value, str) or NUMBER_RE.fullmatch(value) is None:
                    return None, [], "snapshot field %s is not a decimal string" % key
                fields[key] = value
            by_type[ftype] = fields
        symbols[name] = by_type
    return symbols, sorted(unknown), None


def _load_orders(text: str) -> Tuple[Optional[List[dict]], Optional[str]]:
    reader = csv.reader(io.StringIO(text, newline=""), strict=True)
    try:
        header = next(reader)
    except StopIteration:
        return None, "unexpected header"
    except csv.Error:
        return None, "malformed CSV"
    if header != HEADER:
        return None, "unexpected header"
    rows = []
    try:
        for raw in reader:
            if len(raw) != 6:
                return None, "unexpected column count"
            ident, symbol, side, typ, price, quantity = raw
            if ident == "" or symbol == "":
                return None, "missing id or symbol"
            if side not in ("BUY", "SELL"):
                return None, "unexpected side"
            if typ not in ("LIMIT", "MARKET"):
                return None, "unexpected type"
            rows.append(
                {
                    "id": ident,
                    "symbol": symbol,
                    "side": side,
                    "type": typ,
                    "price": price,
                    "quantity": quantity,
                }
            )
    except csv.Error:
        return None, "malformed CSV"
    return rows, None


def _part(check_id: str, order_id: str, detail: str) -> Tuple[str, str, str]:
    return (check_id, order_id, detail)


def _check_order(order: dict, symbols: dict) -> List[Tuple[str, str, str]]:
    findings: List[Tuple[str, str, str]] = []
    oid = order["id"]
    typ = order["type"]
    price_text = order["price"]
    qty_text = order["quantity"]
    skip_rest = False

    if typ == "MARKET":
        if price_text != "":
            findings.append(_part("number-format", oid, "price"))
            skip_rest = True
    else:
        if NUMBER_RE.fullmatch(price_text) is None:
            findings.append(_part("number-format", oid, "price"))
            skip_rest = True
    if NUMBER_RE.fullmatch(qty_text) is None:
        findings.append(_part("number-format", oid, "quantity"))
        skip_rest = True

    filters = symbols.get(order["symbol"])
    if filters is None:
        findings.append(_part("number-format", oid, "unknown-symbol"))
        skip_rest = True

    if skip_rest:
        return findings

    assert filters is not None
    qty = _dec(qty_text)

    if typ == "LIMIT":
        price = _dec(price_text)
        pf = filters.get("PRICE_FILTER")
        if pf is not None:
            if not _disabled(pf["minPrice"]) and price < _dec(pf["minPrice"]):
                findings.append(_part("price-filter", oid, "minPrice"))
            if not _disabled(pf["maxPrice"]) and price > _dec(pf["maxPrice"]):
                findings.append(_part("price-filter", oid, "maxPrice"))
            if not _disabled(pf["tickSize"]) and not _on_grid(price, pf["tickSize"]):
                findings.append(_part("price-filter", oid, "tickSize"))

    lot_filters = []
    if "LOT_SIZE" in filters:
        lot_filters.append(filters["LOT_SIZE"])
    if typ == "MARKET" and "MARKET_LOT_SIZE" in filters:
        lot_filters.append(filters["MARKET_LOT_SIZE"])
    if any(not _disabled(lot["minQty"]) and qty < _dec(lot["minQty"]) for lot in lot_filters):
        findings.append(_part("lot-size", oid, "minQty"))
    if any(not _disabled(lot["maxQty"]) and qty > _dec(lot["maxQty"]) for lot in lot_filters):
        findings.append(_part("lot-size", oid, "maxQty"))
    if any(not _disabled(lot["stepSize"]) and not _on_grid(qty, lot["stepSize"]) for lot in lot_filters):
        findings.append(_part("lot-size", oid, "stepSize"))

    if typ == "LIMIT":
        price = _dec(price_text)
        product = _exact_product(price, qty)
        notional_filters = []
        if "NOTIONAL" in filters:
            notional_filters.append(filters["NOTIONAL"])
        if "MIN_NOTIONAL" in filters:
            notional_filters.append(filters["MIN_NOTIONAL"])
        if any(not _disabled(band["minNotional"]) and product < _dec(band["minNotional"]) for band in notional_filters):
            findings.append(_part("notional", oid, "minNotional"))
        if any(
            "maxNotional" in band and not _disabled(band["maxNotional"]) and product > _dec(band["maxNotional"])
            for band in notional_filters
        ):
            findings.append(_part("notional", oid, "maxNotional"))
    else:
        findings.append(_part("not-checked", oid, "notional"))

    return findings


def run(rules_text: str, orders_text: str) -> Tuple[int, str, str]:
    symbols, unknown, err = _load_snapshot(rules_text)
    if err is not None:
        return 2, "", "error: " + err + "\n"
    orders, err = _load_orders(orders_text)
    if err is not None:
        return 2, "", "error: " + err + "\n"
    assert symbols is not None and orders is not None
    lines: List[str] = []
    for ftype in unknown:
        lines.append("not-checked filter %s: ignored" % ftype)
    findings: List[Tuple[int, int, str]] = []
    for index, order in enumerate(orders):
        for check_id, oid, detail in _check_order(order, symbols):
            findings.append((index, CHECK_ORDER[check_id], "%s order %s: %s" % (check_id, oid, detail)))
    findings.sort(key=lambda item: (item[0], item[1]))
    for _, _, line in findings:
        lines.append(line)
    text = ("\n".join(lines) + "\n") if lines else ""
    hard = any(line.startswith(("number-format ", "price-filter ", "lot-size ", "notional ")) for line in lines)
    return (1 if hard else 0), text, ""


def main(argv: Optional[Sequence[str]] = None) -> int:
    if argv is None:
        argv = sys.argv[1:]
    rules_path, orders_path, err = _parse_args(argv)
    if err is not None:
        return _error(err)
    assert rules_path is not None and orders_path is not None
    rules_text, err = _read_file(rules_path, "rules")
    if err is not None:
        return _error(err)
    orders_text, err = _read_file(orders_path, "orders")
    if err is not None:
        return _error(err)
    assert rules_text is not None and orders_text is not None
    code, out, err_text = run(rules_text, orders_text)
    if out:
        sys.stdout.write(out)
    if err_text:
        sys.stderr.write(err_text)
    return code
