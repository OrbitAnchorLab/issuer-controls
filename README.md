# issuer-controls

Inventory active issuer flags and authorized trustline counts for each issued asset. Flags describe capabilities and do not establish issuer trustworthiness.

## Compare two USD issuers

[Try the interactive demo](https://orbitanchorlab.github.io/.github/#demo/issuer-controls) · [Open issues](https://github.com/OrbitAnchorLab/issuer-controls/issues)

BANK has 15 authorized trustlines across EUR and USD. The four USD trustlines at TRUST belong to a different issuer.

Choose **Download JSON** in the demo. From this repository, run the following with the downloaded file in your current directory. This example uses synthetic records and requires only Python 3.11 or newer.

```sh
python3 report.py --by-issuer < issuer-controls-demo.snapshot.json
```

## Install the preview

From a source checkout on Python 3.11 or newer, run these commands in a virtual environment. The installed command has no runtime dependencies beyond Python.

```sh
python -m pip install .
stellar-issuer-controls --version
stellar-issuer-controls --testnet --save-input testnet.snapshot.json > first.json
stellar-issuer-controls < testnet.snapshot.json > replay.json
diff -u first.json replay.json
```

The last command should produce no differences. Use a fresh filename for each capture. The CLI refuses to replace an existing snapshot. A snapshot contains the input to the analysis, including any identifiers in the response. Keep it private when processing customer data.

Use `--mainnet` for read-only access to the public Stellar network. Without a network option the command reads stdin. Snapshots do not record the network, so keep the network name in your filename.

## Inventory assets by issuer

```sh
stellar-issuer-controls --by-issuer < example.json
```

USD issued by A and USD issued by B appear in separate groups. Each issuer has a sorted code list, a sum of authorized trustlines and the enabled flags for each code. An account holding multiple assets can contribute multiple trustlines. Repeated identical observations of an asset count once. A partial page may omit other assets from the same issuer. Use the default per-asset mode for baseline comparisons.

## Python integration

```python
import json
from pathlib import Path
from stellar_issuer_controls import analyze

snapshot = json.loads(Path("testnet.snapshot.json").read_text())
print(analyze(snapshot))
```

## Try it offline

Use Python 3.11 or newer with the standard library. Run from the repository root. The sample identifiers are synthetic.

```sh
python3 report.py < example.json
```

```json
{
  "USD:A": {
    "authorized": 2,
    "enabled": [
      "auth_required"
    ]
  },
  "USD:B": {
    "authorized": 2,
    "enabled": []
  }
}
```

## Compare issuer controls and authorized trustline counts

```sh
python3 report.py --baseline example.json < workflow.json
```

For USD:A the required flag switches off, the revocable flag switches on and authorized trustlines decrease by one. USD:B appears only in the earlier sample. USD:C appears only in the later one.

```json
{
  "changed": {
    "USD:A": {
      "authorized_delta": -1,
      "disabled": [
        "auth_required"
      ],
      "enabled": [
        "auth_revocable"
      ]
    }
  },
  "only_after": [
    "USD:C"
  ],
  "only_before": [
    "USD:B"
  ]
}
```

Use snapshots with the same network and coverage. An asset missing from a page may still exist. Only enabled flags are tracked, so an omitted flag and a false flag look alike. Conflicting observations of one asset in a single input are rejected.

## Audit trustline authorization states

Use `--trustline-states` for a single-snapshot, per-asset breakdown of `authorized`, `unauthorized`, and `authorized_to_maintain_liabilities` counts. One holder can have multiple trustlines. Explicit zeroes are preserved. An absent count is unknown, and `total` is null if any state is unknown. Asset keys retain both code and issuer.

```sh
python3 report.py --trustline-states < trustline-states.json
```

USD:A has 7 authorized, 2 unauthorized and 1 authorized-to-maintain-liabilities trustline, for a total of 10. USD:B is the same code from another issuer. Its explicit zero authorized count is retained, while the omitted unauthorized count makes the total unknown.

```json
{
  "USD:A": {
    "authorized": 7,
    "authorized_to_maintain_liabilities": 1,
    "enabled": [],
    "total": 10,
    "unauthorized": 2
  },
  "USD:B": {
    "authorized": 0,
    "authorized_to_maintain_liabilities": 3,
    "enabled": [],
    "total": null,
    "unauthorized": null
  }
}
```

Use this mode separately from `--baseline`, `--partial` and `--by-issuer`.

## Compare partial issuer flag exports

Use `--partial` with `--baseline` when snapshots may omit flag names. A flag is enabled or disabled only when it is present in both snapshots. Names present on just one side are listed separately in `flags_missing_before` or `flags_missing_after`; a false flag absent from the other snapshot is not reported as disabled. Asset identity continues to include both code and issuer.

```sh
python3 report.py --partial --baseline partial-baseline.json < workflow.json
```

In this sample, `auth_required` is disabled on USD:A, `auth_revocable` is newly observed, and `auth_immutable` was false in the baseline but is absent from the later export. USD:B and USD:C remain separate because their issuers differ.

```json
{
  "changed": {
    "USD:A": {
      "authorized_delta": -1,
      "disabled": ["auth_required"],
      "enabled": [],
      "flags_missing_after": ["auth_immutable"],
      "flags_missing_before": ["auth_revocable"]
    }
  },
  "only_after": ["USD:C"],
  "only_before": ["USD:B"]
}
```

Without `--partial`, baseline comparisons keep their existing behavior and output. Partial mode requires a baseline and cannot be combined with `--by-issuer`.

## Read Stellar Testnet

```sh
python3 report.py --testnet --pages 2
```

[Inspect the raw Horizon response](https://horizon-testnet.stellar.org/assets?order=desc&limit=100). The offline command expects the same JSON structure. Save the raw response to replay an observation later. Report output has a different structure.

Live reads default to one page. Use `--pages N` with either network for 1 to 20 pages, each containing up to 100 rows. The last paging token selects the next page. An empty page stops the scan. Pages can change during collection.

The CLI writes JSON to stdout. Input and network errors return status 1 with a diagnostic on stderr. Invalid command options return status 2. The tool reads public data and never needs a wallet or signing key.

## Development

Run `python3 -m unittest -v` for the offline suite. See [contributing](CONTRIBUTING.md) for a project idea and how to report an unexpected result.

Licensed under [Apache-2.0](LICENSE).
