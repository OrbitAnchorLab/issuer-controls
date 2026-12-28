"""Inventory active issuer flags and authorized trustline counts for each issued asset."""

import argparse
import json
import sys
from urllib.parse import urlencode
from urllib.request import urlopen

URL = "https://horizon-testnet.stellar.org/assets?order=desc&limit=100"


def records(data):
    rows = data["_embedded"]["records"]
    if not isinstance(rows, list) or not all(isinstance(r, dict) for r in rows):
        raise ValueError("expected an array of Horizon records")
    return rows


def fetch_pages(count, fetch):
    combined = []
    cursors = set()
    url = URL
    for index in range(count):
        batch = records(fetch(url))
        if not batch:
            break
        combined.extend(batch)
        if index + 1 < count:
            cursor = batch[-1]["paging_token"]
            if not cursor or cursor in cursors:
                raise ValueError("missing or stalled Horizon cursor")
            cursors.add(cursor)
            url = URL + "&" + urlencode({"cursor": cursor})
    return {"_embedded": {"records": combined}}


def natural(value):
    if (
        type(value) not in (str, int)
        or not str(value).isascii()
        or not str(value).isdigit()
    ):
        raise ValueError("expected a non-negative integer")
    return int(value)


def analyze(data):
    assets = {}
    for row in records(data):
        key = row["asset_code"] + ":" + row["asset_issuer"]
        flags = row["flags"]
        if not isinstance(flags, dict) or not all(
            type(v) is bool for v in flags.values()
        ):
            raise ValueError("expected boolean issuer flags")
        item = {
            "enabled": sorted(k for k, v in flags.items() if v),
            "authorized": natural(row["accounts"]["authorized"]),
        }
        if key in assets and assets[key] != item:
            raise ValueError(f"conflicting observations for {key}")
        assets[key] = item
    return assets


def compare(before, after):
    changes = {}
    for key in before.keys() & after.keys():
        old, new = before[key], after[key]
        if old != new:
            changes[key] = {
                "enabled": sorted(set(new["enabled"]) - set(old["enabled"])),
                "disabled": sorted(set(old["enabled"]) - set(new["enabled"])),
                "authorized_delta": new["authorized"] - old["authorized"],
            }
    return {
        "changed": changes,
        "only_before": sorted(before.keys() - after.keys()),
        "only_after": sorted(after.keys() - before.keys()),
    }


def fetch(url):
    with urlopen(url, timeout=20) as response:
        return json.load(response)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--testnet",
        action="store_true",
        help="read from Stellar Testnet instead of stdin",
    )
    parser.add_argument(
        "--baseline",
        metavar="FILE",
        help="compare against an earlier raw Horizon response",
    )
    parser.add_argument(
        "--pages",
        type=int,
        default=None,
        help="fetch 1 to 20 Testnet pages of up to 100 records each",
    )
    args = parser.parse_args()
    if args.pages is not None and (not args.testnet or not 1 <= args.pages <= 20):
        parser.error("--pages requires --testnet and a value from 1 to 20")
    try:
        data = (
            fetch_pages(args.pages or 1, fetch)
            if args.testnet
            else json.load(sys.stdin)
        )
        result = analyze(data)
        if args.baseline:
            with open(args.baseline, encoding="utf-8") as stream:
                result = compare(analyze(json.load(stream)), result)
        print(json.dumps(result, indent=2, sort_keys=True))
        return 0
    except (OSError, KeyError, ValueError, TypeError, ArithmeticError) as error:
        print(f"Cannot process Horizon data: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
