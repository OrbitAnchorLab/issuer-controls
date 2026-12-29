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


def fetch_pages(count, fetch, endpoint=URL):
    combined = []
    cursors = set()
    url = endpoint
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
            url = endpoint + "&" + urlencode({"cursor": cursor})
    return {"_embedded": {"records": combined}}


def natural(value):
    if (
        type(value) not in (str, int)
        or not str(value).isascii()
        or not str(value).isdigit()
    ):
        raise ValueError("expected a non-negative integer")
    return int(value)


def analyze(data, partial=False, *, trustline_states=False):
    assets = {}
    for row in records(data):
        key = row["asset_code"] + ":" + row["asset_issuer"]
        flags = row["flags"]
        if not isinstance(flags, dict) or not all(
            type(v) is bool for v in flags.values()
        ):
            raise ValueError("expected boolean issuer flags")
        accounts = row["accounts"]
        if not isinstance(accounts, dict):
            raise ValueError("expected issuer account counts")
        item = {"enabled": sorted(k for k, v in flags.items() if v)}
        if trustline_states:
            count_names = (
                "authorized",
                "unauthorized",
                "authorized_to_maintain_liabilities",
            )
            counts = {
                name: natural(accounts[name]) if name in accounts else None
                for name in count_names
            }
            item.update(counts)
            item["total"] = (
                sum(counts.values())
                if all(count is not None for count in counts.values())
                else None
            )
        else:
            item["authorized"] = natural(accounts["authorized"])
        if partial:
            item["flags"] = flags.copy()
        if key in assets and assets[key] != item:
            raise ValueError(f"conflicting observations for {key}")
        assets[key] = item
    return assets


def compare(before, after, partial=False):
    changes = {}
    for key in before.keys() & after.keys():
        old, new = before[key], after[key]
        if partial:
            old_flags, new_flags = old["flags"], new["flags"]
            common = old_flags.keys() & new_flags.keys()
            change = {
                "enabled": sorted(
                    flag for flag in common if not old_flags[flag] and new_flags[flag]
                ),
                "disabled": sorted(
                    flag for flag in common if old_flags[flag] and not new_flags[flag]
                ),
                "authorized_delta": new["authorized"] - old["authorized"],
                "flags_missing_before": sorted(new_flags.keys() - old_flags.keys()),
                "flags_missing_after": sorted(old_flags.keys() - new_flags.keys()),
            }
            if any(
                (
                    change["enabled"],
                    change["disabled"],
                    change["authorized_delta"],
                    change["flags_missing_before"],
                    change["flags_missing_after"],
                )
            ):
                changes[key] = change
        elif old != new:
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


def by_issuer(assets):
    groups = {}
    for key, item in sorted(assets.items()):
        code, issuer = key.split(":", 1)
        group = groups.setdefault(
            issuer, {"codes": [], "authorized": 0, "enabled_by_code": {}}
        )
        group["codes"].append(code)
        group["authorized"] += item["authorized"]
        group["enabled_by_code"][code] = item["enabled"]
    return groups


def fetch(url):
    with urlopen(url, timeout=20) as response:
        return json.load(response)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", action="version", version="%(prog)s 0.2.0")
    parser.add_argument(
        "--save-input", metavar="PATH", help="write replayable input JSON to a new file"
    )
    network = parser.add_mutually_exclusive_group()
    network.add_argument(
        "--mainnet",
        action="store_true",
        help="read public Stellar network data via Horizon",
    )
    network.add_argument(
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
        "--partial",
        action="store_true",
        help="compare only issuer flags present in both baseline and current snapshots",
    )
    parser.add_argument(
        "--pages",
        type=int,
        default=None,
        help="fetch 1 to 20 Horizon pages of up to 100 records each",
    )
    parser.add_argument(
        "--by-issuer",
        action="store_true",
        help="group authorized trustlines and asset codes by issuer",
    )
    parser.add_argument(
        "--trustline-states",
        action="store_true",
        help="report per-asset counts for each trustline authorization state",
    )
    args = parser.parse_args()
    if args.baseline and args.by_issuer:
        parser.error("use --baseline and --by-issuer separately")
    if args.trustline_states and args.baseline:
        parser.error("--trustline-states is a single-snapshot report")
    if args.trustline_states and args.by_issuer:
        parser.error("--trustline-states and --by-issuer cannot be combined")
    if args.partial and not args.baseline:
        parser.error("--partial requires --baseline")
    if args.partial and args.by_issuer:
        parser.error("--partial and --by-issuer cannot be combined")

    if args.pages is not None and (
        not (args.testnet or args.mainnet) or not 1 <= args.pages <= 20
    ):
        parser.error("--pages requires --testnet or --mainnet and a value from 1 to 20")
    try:
        endpoint = (
            URL.replace("horizon-testnet.stellar.org", "horizon.stellar.org")
            if args.mainnet
            else URL
        )
        data = (
            fetch_pages(args.pages or 1, fetch, endpoint)
            if args.testnet or args.mainnet
            else json.load(sys.stdin)
        )
        result = analyze(
            data, partial=args.partial, trustline_states=args.trustline_states
        )
        if args.by_issuer:
            result = by_issuer(result)
        if args.baseline:
            with open(args.baseline, encoding="utf-8") as stream:
                result = compare(
                    analyze(json.load(stream), partial=args.partial),
                    result,
                    partial=args.partial,
                )
        output = json.dumps(result, indent=2, sort_keys=True)
        if args.save_input:
            with open(args.save_input, "x", encoding="utf-8") as stream:
                json.dump(data, stream)
                stream.write("\n")
        print(output)
        return 0
    except (OSError, KeyError, ValueError, TypeError, ArithmeticError) as error:
        print(f"Cannot process Horizon data: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
