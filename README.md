# issuer-controls

Inventory active issuer flags and authorized trustline counts for each issued asset. Flags describe capabilities and do not establish issuer trustworthiness.

## Run

Use Python 3.11 or newer. No installation or keys are needed.

```sh
python3 report.py < example.json
python3 report.py --testnet
python3 -m unittest
```

The live command reads a single response from [assets](https://horizon-testnet.stellar.org/assets?order=desc&limit=100).
For offline analysis pipe a Horizon JSON response into standard input.
Use a single network and avoid overlapping records. No pagination or deduplication is performed.

## Example output

```json
{
  "USD:A": {
    "enabled": [
      "auth_required"
    ],
    "authorized": 2
  },
  "USD:B": {
    "enabled": [],
    "authorized": 2
  }
}
```

## Contributing

Include a minimal synthetic Horizon fixture and a regression test with each behavior change.
Keep tests offline and avoid including private customer data.

Licensed under Apache-2.0.
