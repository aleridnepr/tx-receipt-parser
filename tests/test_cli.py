import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from src.cli import main

FAILED_RECEIPT = {
    "transactionHash": "0xbb",
    "blockNumber": 17,
    "status": "0x0",
    "gasUsed": 21000,
    "effectiveGasPrice": 1000000000,
    "logs": [],
}


class CliTest(unittest.TestCase):
    def write_document(self, payload) -> Path:
        handle = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8")
        json.dump(payload, handle)
        handle.close()
        self.addCleanup(Path(handle.name).unlink)
        return Path(handle.name)

    def test_failed_only_prints_one_row(self):
        path = self.write_document([FAILED_RECEIPT])
        out = io.StringIO()
        with redirect_stdout(out):
            code = main([str(path), "--failed-only"])
        self.assertEqual(code, 0)
        self.assertIn("failed", out.getvalue())
        self.assertIn("receipts=1", out.getvalue())

    def test_json_output_is_parseable(self):
        path = self.write_document([FAILED_RECEIPT])
        out = io.StringIO()
        with redirect_stdout(out):
            main([str(path), "--json"])
        document = json.loads(out.getvalue())
        self.assertEqual(document["summary"]["count"], 1)
        self.assertTrue(document["receipts"][0]["failed"])

    def test_missing_file_returns_input_error(self):
        err = io.StringIO()
        with redirect_stderr(err):
            code = main(["does-not-exist.json"])
        self.assertEqual(code, 2)
        self.assertIn("receipt:", err.getvalue())
