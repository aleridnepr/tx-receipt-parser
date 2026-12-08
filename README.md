# tx-receipt-parser

A small reader for exported transaction receipts. It answers three questions
per transaction: did it succeed, how much gas did it burn, and how many log
entries did it emit. Input is a JSON export; output is either a fixed-width
table or a machine readable document.

## Quick start

python -m src.cli receipts.json --failed-only

## Flags

| Flag | Default | Effect |
| --- | --- | --- |
| `path` | required | JSON file holding one receipt or a list |
| `--failed-only` | off | keep receipts whose `status` is `0` |
| `--json` | off | emit JSON instead of the table |
| `--sort` | `input` | order rows by `input`, `gas` or `logs` |

Ordering is stable: rows with equal keys keep the order they had in the input
document. Exit codes: `0` on success, `2` when the file cannot be read or a
receipt field cannot be interpreted. Diagnostics go to stderr and never mix
with the report on stdout.

## Accepted input

Quantities may be hex strings (`"0x5208"`), decimal strings (`"21000"`) or
plain integers, matching what common exporters produce. A document may be a
single receipt object, a bare list, or an object with a `receipts` key.

```json
[
  {
    "transactionHash": "0x8f2c",
    "blockNumber": "0x10",
    "status": "0x1",
    "gasUsed": "0x5208",
    "effectiveGasPrice": "0x3b9aca00",
    "logs": [{"address": "0x1"}, {"address": "0x2"}]
  }
]
```

## Sample output

```
$ python -m src.cli receipts.json --failed-only
tx                        block status         gas  logs
-------------------------------------------------------
0xbb                         17 failed       21000     0

receipts=1 failed=1 gas=21000 logs=0 cost=0.000021 ETH
```

## Method

`parse_quantity` normalises the three quantity encodings; `Receipt` holds the
reduced view of one transaction; `summarize` folds a sequence into count,
failures, total gas, log total and wei cost. Cost is
`gasUsed * effectiveGasPrice`, rendered in ETH with six decimals. The tool
never writes to disk and makes no network call.

## Tests

python -m unittest discover -s tests -v

## Limitations

Receipts are read whole into memory, so very large exports should be split
before parsing. Log decoding is out of scope: only the count is reported, not
the event topics or payloads.
