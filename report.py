import argparse
import json
import sys
from urllib.request import urlopen

URL = 'https://horizon-testnet.stellar.org/assets?order=desc&limit=100'


def analyze(data):
    rows = data["_embedded"]["records"]
    return {r['asset_code'] + ':' + r['asset_issuer']:
            dict(enabled=sorted(k for k, v in r['flags'].items() if v),
                 authorized=int(r['accounts']['authorized']))
            for r in rows}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--testnet", action="store_true")
    args = parser.parse_args()
    try:
        if args.testnet:
            with urlopen(URL, timeout=20) as response:
                data = json.load(response)
        else:
            data = json.load(sys.stdin)
        print(json.dumps(analyze(data), indent=2, sort_keys=True))
    except (OSError, KeyError, ValueError, TypeError, ArithmeticError) as error:
        sys.exit(f"Cannot process Horizon data: {error}")
