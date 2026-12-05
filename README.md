# order-filter-check

Offline check of planned paper orders against a saved exchange rule snapshot.

[![Checks](https://github.com/bde-labs/order-filter-check/actions/workflows/checks.yml/badge.svg)](https://github.com/bde-labs/order-filter-check/actions/workflows/checks.yml) ![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue) ![Zero Dependencies](https://img.shields.io/badge/dependencies-none-brightgreen) ![MIT License](https://img.shields.io/badge/license-MIT-green)

Offline pre-flight check for a file of planned paper-trading orders against a saved snapshot of exchange trading rules. It lists orders the snapshot would reject: a price off the price grid or outside its bounds, a quantity off the size grid or outside its bounds, a notional value outside the allowed band, and numbers written in a form that should not be sent (exponent notation, a sign, a comma, or blank where a number is required).

This checks a file against a saved rule snapshot. Rules change, so the snapshot must be current. It does not place, price, or recommend orders. A clean result does not mean an exchange will accept the order. Balances, rate limits, and percent-price rules are not checked.

## Usage

```bash
python3 -B -m order_filter_check --rules snapshot.json --orders orders.csv
```

Exit 0 means no blocking findings. Exit 1 means at least one number-format, price-filter, lot-size, or notional finding. Exit 2 means the input could not be read or did not match the closed file shape. Informational `not-checked` lines do not change the exit code.

## Samples

The samples use synthetic symbols `AAAZZZ`, `BBBZZZ`, and `CCCZZZ`. See `samples/`.

## Check

`bash check` runs the tests and a short CLI smoke test. Run it from this directory as the repository root.

## Quickstart

Run directly with `uvx` or install with `pipx` (Python 3.9+, zero dependencies):

```sh
# Run without installing on your own snapshot and order file
uvx --from git+https://github.com/bde-labs/order-filter-check order-filter-check --rules snapshot.json --orders orders.csv

# Or install as a CLI command
pipx install git+https://github.com/bde-labs/order-filter-check
order-filter-check --rules snapshot.json --orders orders.csv

# Or clone the repository and run on bundled samples
git clone https://github.com/bde-labs/order-filter-check.git && cd order-filter-check
python3 -B -m order_filter_check --rules samples/rules-base.json --orders samples/orders-clean.csv
```

The bundled clean sample exits 0. The ignored filter is informational and does not change the exit code:

```
not-checked filter PERCENT_PRICE: ignored
```

## Contributing

Bug reports, sanitized fixtures, and rule ideas are welcome. Open an [issue](https://github.com/bde-labs/order-filter-check/issues) or start a [discussion](https://github.com/bde-labs/order-filter-check/discussions). Run `bash check` from the repository root.
