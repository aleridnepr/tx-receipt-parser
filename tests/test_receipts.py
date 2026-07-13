import json
import tempfile
import unittest
from pathlib import Path

from src.receipts import (
    Receipt,
    ReceiptError,
    format_eth,
    load_receipts,
    parse_quantity,
    render_table,
    select_receipts,
    summarize,
)

SUCCESS = {
    "transactionHash": "0xaa",
    "blockNumber": "0x10",
    "status": "0x1",
    "gasUsed": "0x5208",
    "effectiveGasPrice": "0x3b9aca00",
    "logs": [{"address": "0x1"}, {"address": "0x2"}],
}

FAILED = {
    "transactionHash": "0xbb",
    "blockNumber": 17,
    "status": "0x0",
    "gasUsed": 21000,
    "effectiveGasPrice": 1000000000,
    "logs": [],
}


class ParseQuantityTest(unittest.TestCase):
    def test_hex_string(self):
        self.assertEqual(parse_quantity("0x5208"), 21000)

    def test_decimal_forms(self):
        self.assertEqual(parse_quantity("21000"), 21000)
        self.assertEqual(parse_quantity(21000), 21000)

    def test_bad_values_rejected(self):
        for value in ("-1", "0xzz", -5, None, True):
            with self.assertRaises(ReceiptError):
                parse_quantity(value)


class ReceiptTest(unittest.TestCase):
    def test_from_mapping_reduces_fields(self):
        receipt = Receipt.from_mapping(SUCCESS)
        self.assertEqual(receipt.gas_used, 21000)
        self.assertEqual(receipt.log_count, 2)
        self.assertFalse(receipt.failed)
        self.assertEqual(receipt.gas_cost_wei, 21000 * 10 ** 9)

    def test_logs_must_be_a_list(self):
        with self.assertRaises(ReceiptError):
            Receipt.from_mapping({"logs": "nope"})


class SelectionTest(unittest.TestCase):
    def setUp(self):
        self.receipts = [Receipt.from_mapping(SUCCESS, 0), Receipt.from_mapping(FAILED, 1)]

    def test_failed_only(self):
        selected = select_receipts(self.receipts, failed_only=True)
        self.assertEqual([item.tx_hash for item in selected], ["0xbb"])

    def test_sort_by_logs(self):
        selected = select_receipts(self.receipts, order="logs")
        self.assertEqual([item.log_count for item in selected], [2, 0])

    def test_summary_totals(self):
        summary = summarize(self.receipts)
        self.assertEqual(summary.count, 2)
        self.assertEqual(summary.failed, 1)
        self.assertEqual(summary.gas_used, 42000)
        self.assertEqual(summary.log_count, 2)


class LoadTest(unittest.TestCase):
    def write_document(self, payload) -> Path:
        handle = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8")
        json.dump(payload, handle)
        handle.close()
        self.addCleanup(Path(handle.name).unlink)
        return Path(handle.name)

    def test_list_document(self):
        path = self.write_document([SUCCESS, FAILED])
        self.assertEqual(len(load_receipts(path)), 2)

    def test_wrapped_document(self):
        path = self.write_document({"receipts": [SUCCESS]})
        self.assertEqual(len(load_receipts(path)), 1)

    def test_invalid_json(self):
        handle = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8")
        handle.write("{broken")
        handle.close()
        self.addCleanup(Path(handle.name).unlink)
        with self.assertRaises(ReceiptError):
            load_receipts(Path(handle.name))


class RenderTest(unittest.TestCase):
    def test_table_has_summary_line(self):
        text = render_table([Receipt.from_mapping(FAILED)])
        self.assertIn("failed", text)
        self.assertIn("receipts=1", text)

    def test_eth_formatting(self):
        self.assertEqual(format_eth(21000 * 10 ** 9), "0.000021")
