"""Regression tests: first install, suggested rollback command, multi-word keyword recall."""

from __future__ import annotations

import contextlib
import io
import os
import shlex
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import install
import soul_host
import soul_mcp_server
from soul_kernel import EpisodeInput, SoulKernel


class FirstInstallTests(unittest.TestCase):
    def test_admin_key_created_when_soul_dir_is_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            soul_dir = Path(tmp) / "nested" / ".soul"
            with contextlib.redirect_stdout(io.StringIO()):
                key_path = install.init_admin_key(soul_dir)
                first = key_path.read_text(encoding="utf-8")
                install.init_admin_key(soul_dir)
            self.assertEqual(len(first.strip()), 64)
            self.assertEqual(key_path.read_text(encoding="utf-8"), first, "re-run must keep the key")


class KernelTestCase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.kernel = SoulKernel(db_path=os.path.join(tmp.name, "soul.db"))
        self.addCleanup(self.kernel.close)


class SuggestedRollbackCommandTests(KernelTestCase):
    def test_suggested_command_is_accepted_by_soul_host(self):
        cases = {
            "no authorization": {},
            "chat session": {"session_id": "chat_1"},
            "unknown human event": {"human_event_ref": "hev_missing"},
        }
        for name, extra in cases.items():
            with self.subTest(name), mock.patch.object(soul_mcp_server, "_kernel", self.kernel):
                res = soul_mcp_server._tool_soul_rollback({"target_version": 3, **extra})
                self.assertTrue(res.get("requires_out_of_band"), res)
                program, *argv = shlex.split(res["command"])
                self.assertEqual(program, "soul-host")
                with mock.patch.object(soul_host, "rollback_identity_cmd", return_value={}) as rollback, \
                        contextlib.redirect_stdout(io.StringIO()), \
                        contextlib.redirect_stderr(io.StringIO()):
                    try:
                        code = soul_host.main(argv)
                    except SystemExit:
                        self.fail(f"soul-host rejected suggested command: {res['command']}")
                self.assertEqual(code, 0)
                self.assertEqual(rollback.call_args.args[0], 3)


class KeywordRecallTests(KernelTestCase):
    def test_bm25_ranks_rare_term_above_common_words(self):
        # The word-count fallback prefers the decoys (more shared words);
        # only a working FTS query puts the rare term first.
        target = "blue green canary rollout"
        decoys = [f"how does the {w} work" for w in ("printer", "kettle", "garden", "piano", "bicycle")]
        for text in [target, *decoys]:
            self.kernel.ingest_experience(EpisodeInput(source_kind="agent", content=text))
        for query in (
            "how does the canary work?",   # not every word is in the target
            "how does the blue-green work",  # hyphenated term
            "how does the canary work AND",  # FTS5 operator as a plain word
        ):
            with self.subTest(query):
                hits = self.kernel.recall_memories(query, search_mode="bm25", include_quarantined=True)
                self.assertEqual(hits[0]["content"], target)


if __name__ == "__main__":
    unittest.main()
