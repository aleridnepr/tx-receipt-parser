"""Parsing and reporting helpers for Ethereum-style transaction receipts.

Receipts are read from JSON exports, normalised into the Receipt dataclass,
and reduced to the fields this tool reports: status, gas usage, log count and
the resulting fee. Only the standard library is used.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping, Sequence

WEI_PER_GWEI = 10 ** 9
WEI_PER_ETH = 10 ** 18
STATUS_SUCCESS = 1
STATUS_FAILED = 0


class ReceiptError(ValueError):
    """Raised when a receipt document cannot be interpreted."""


def parse_quantity(value: Any, field: str = "quantity") -> int:
    """Convert a JSON quantity into a non-negative integer.

    Exports disagree on encoding: some write "0x5208", others write 21000 and
    a few write "21000". All three forms are accepted; anything else raises
    ReceiptError carrying the offending field name.
    """
    if isinstance(value, bool):
        raise ReceiptError(f"{field}: booleans are not quantities")
    if isinstance(value, int):
        if value < 0:
            raise ReceiptError(f"{field}: negative quantity {value}")
        return value
    if isinstance(value, str):
        text = value.strip()
        if not text:
            raise ReceiptError(f"{field}: empty quantity")
        base = 16 if text.lower().startswith("0x") else 10
        try:
            parsed = int(text, base)
        except ValueError as exc:
            raise ReceiptError(f"{field}: cannot parse {value!r}") from exc
        if parsed < 0:
            raise ReceiptError(f"{field}: negative quantity {value!r}")
        return parsed
    raise ReceiptError(f"{field}: unsupported type {type(value).__name__}")


@dataclass(frozen=True)
class Receipt:
    """Reduced view of a single transaction receipt."""

    tx_hash: str
    block_number: int
    status: int
    gas_used: int
    gas_price: int
    log_count: int
    contract_address: str | None = None

    @property
    def failed(self) -> bool:
        return self.status == STATUS_FAILED

    @property
    def gas_cost_wei(self) -> int:
        return self.gas_used * self.gas_price

    @classmethod
    def from_mapping(cls, raw: Mapping[str, Any], index: int = 0) -> "Receipt":
        if not isinstance(raw, Mapping):
            raise ReceiptError(f"receipt {index}: expected an object")
        logs = raw.get("logs") or []
        if isinstance(logs, (str, bytes)) or not isinstance(logs, Sequence):
            raise ReceiptError(f"receipt {index}: logs must be a list")
        tx_hash = str(raw.get("transactionHash") or raw.get("transaction_hash") or f"receipt-{index}")
        return cls(
            tx_hash=tx_hash,
            block_number=parse_quantity(raw.get("blockNumber", 0), "blockNumber"),
            status=parse_quantity(raw.get("status", STATUS_SUCCESS), "status"),
            gas_used=parse_quantity(raw.get("gasUsed", 0), "gasUsed"),
            gas_price=parse_quantity(raw.get("effectiveGasPrice", raw.get("gasPrice", 0)), "effectiveGasPrice"),
            log_count=len(logs),
            contract_address=raw.get("contractAddress") or None,
        )


@dataclass(frozen=True)
class Summary:
    """Aggregates over a sequence of receipts."""

    count: int
    failed: int
    gas_used: int
    cost_wei: int
    log_count: int


def summarize(receipts: Sequence[Receipt]) -> Summary:
    """Fold receipts into counts and totals."""
    return Summary(
        count=len(receipts),
        failed=sum(1 for item in receipts if item.failed),
        gas_used=sum(item.gas_used for item in receipts),
        cost_wei=sum(item.gas_cost_wei for item in receipts),
        log_count=sum(item.log_count for item in receipts),
    )


def load_receipts(path: Path) -> list[Receipt]:
    """Read a JSON file holding one receipt, a bare list, or {"receipts": [...]}."""
    text = Path(path).read_text(encoding="utf-8")
    try:
        document = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ReceiptError(f"{path}: invalid JSON ({exc.msg})") from exc
    if isinstance(document, Mapping):
        entries = document.get("receipts", [document])
    elif isinstance(document, list):
        entries = document
    else:
        raise ReceiptError(f"{path}: expected an object or a list")
    if not isinstance(entries, list):
        raise ReceiptError(f"{path}: 'receipts' must be a list")
    return [Receipt.from_mapping(entry, index) for index, entry in enumerate(entries)]


def select_receipts(receipts: Sequence[Receipt], failed_only: bool = False, order: str = "input") -> list[Receipt]:
    """Filter and order receipts for display."""
    selected = [item for item in receipts if item.failed] if failed_only else list(receipts)
    if order == "gas":
        selected.sort(key=lambda item: item.gas_used, reverse=True)
    elif order == "logs":
        selected.sort(key=lambda item: item.log_count, reverse=True)
    return selected


def short_hash(tx_hash: str, width: int = 18) -> str:
    """Trim long hashes so table columns stay aligned."""
    return tx_hash if len(tx_hash) <= width else tx_hash[:width]


def format_eth(wei: int) -> str:
    """Render a wei amount as ETH with six decimals."""
    return f"{wei / WEI_PER_ETH:.6f}"


def render_table(receipts: Sequence[Receipt]) -> str:
    """Build the fixed-width table shown by the CLI."""
    header = f"{'tx':<18} {'block':>9} {'status':<7} {'gas':>9} {'logs':>5}"
    lines = [header, "-" * len(header)]
    for receipt in receipts:
        status = "failed" if receipt.failed else "ok"
        lines.append(
            f"{short_hash(receipt.tx_hash):<18} {receipt.block_number:>9} {status:<7} "
            f"{receipt.gas_used:>9} {receipt.log_count:>5}"
        )
    summary = summarize(receipts)
    lines.append("")
    lines.append(
        f"receipts={summary.count} failed={summary.failed} gas={summary.gas_used} "
        f"logs={summary.log_count} cost={format_eth(summary.cost_wei)} ETH"
    )
    return "\n".join(lines)


def render_json(receipts: Sequence[Receipt]) -> str:
    """Build the machine readable document emitted by --json."""
    summary = summarize(receipts)
    document = {
        "receipts": [
            {
                "tx_hash": item.tx_hash,
                "block_number": item.block_number,
                "status": item.status,
                "failed": item.failed,
                "gas_used": item.gas_used,
                "gas_price": item.gas_price,
                "gas_cost_wei": item.gas_cost_wei,
                "log_count": item.log_count,
                "contract_address": item.contract_address,
            }
            for item in receipts
        ],
        "summary": {
            "count": summary.count,
            "failed": summary.failed,
            "gas_used": summary.gas_used,
            "cost_wei": summary.cost_wei,
            "log_count": summary.log_count,
        },
    }
    return json.dumps(document, indent=2)
