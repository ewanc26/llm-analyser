"""Tests for the support hint rules."""

import io
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from src.llm_analyser import support_notice as sn

DAY = 24 * 60 * 60


class IsDueTests(unittest.TestCase):
    def test_not_due_without_first_seen(self):
        self.assertFalse(sn.is_due({}, 1000 * DAY))

    def test_not_due_before_14_days(self):
        self.assertFalse(sn.is_due({"first_seen": 0}, 13 * DAY))

    def test_due_after_14_days(self):
        self.assertTrue(sn.is_due({"first_seen": 0}, 14 * DAY))

    def test_not_due_within_180_days_of_last_show(self):
        state = {"first_seen": 0, "last_shown": 20 * DAY}
        self.assertFalse(sn.is_due(state, 199 * DAY))

    def test_due_again_after_180_days(self):
        state = {"first_seen": 0, "last_shown": 20 * DAY}
        self.assertTrue(sn.is_due(state, 200 * DAY))

    def test_opt_out_is_permanent(self):
        state = {"first_seen": 0, "opted_out": True}
        self.assertFalse(sn.is_due(state, 1000 * DAY))


class MaybeShowTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.path = Path(self._tmp.name) / "support-notice.json"
        self._env = mock.patch.dict(os.environ, {}, clear=False)
        self._env.start()
        os.environ.pop(sn.OPT_OUT_ENV, None)

    def tearDown(self):
        self._env.stop()
        self._tmp.cleanup()

    def test_never_shows_when_not_interactive(self):
        out = io.StringIO()
        shown = sn.maybe_show_support_hint(
            stream=out, interactive=False, state_path=self.path, now=100 * DAY
        )
        self.assertFalse(shown)
        self.assertEqual(out.getvalue(), "")
        self.assertFalse(self.path.exists())

    def test_first_run_records_and_does_not_show(self):
        out = io.StringIO()
        shown = sn.maybe_show_support_hint(
            stream=out, interactive=True, state_path=self.path, now=0
        )
        self.assertFalse(shown)
        self.assertEqual(sn.load_state(self.path)["first_seen"], 0)

    def test_shows_once_due_then_waits_180_days(self):
        sn.maybe_show_support_hint(
            stream=io.StringIO(), interactive=True, state_path=self.path, now=0
        )
        out = io.StringIO()
        self.assertTrue(
            sn.maybe_show_support_hint(
                stream=out, interactive=True, state_path=self.path, now=14 * DAY
            )
        )
        self.assertIn("ko-fi.com/ewancroft", out.getvalue())
        again = io.StringIO()
        self.assertFalse(
            sn.maybe_show_support_hint(
                stream=again, interactive=True, state_path=self.path, now=100 * DAY
            )
        )
        self.assertEqual(again.getvalue(), "")

    def test_env_opt_out_suppresses_everything(self):
        os.environ[sn.OPT_OUT_ENV] = "1"
        shown = sn.maybe_show_support_hint(
            stream=io.StringIO(), interactive=True, state_path=self.path, now=0
        )
        self.assertFalse(shown)
        self.assertFalse(self.path.exists())

    def test_opt_out_persists(self):
        sn.maybe_show_support_hint(
            stream=io.StringIO(), interactive=True, state_path=self.path, now=0
        )
        sn.opt_out(self.path)
        self.assertFalse(
            sn.maybe_show_support_hint(
                stream=io.StringIO(),
                interactive=True,
                state_path=self.path,
                now=400 * DAY,
            )
        )

    def test_corrupt_state_is_treated_as_empty(self):
        self.path.write_text("not json", encoding="utf-8")
        self.assertEqual(sn.load_state(self.path), {})


if __name__ == "__main__":
    unittest.main()
