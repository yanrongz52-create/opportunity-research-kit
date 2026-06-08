"""End-to-end pipeline regression test.

Runs the toy pipeline and verifies it produces the golden counts in
``fixtures/toy_expected_outputs.json``. Anyone modifying the pipeline
must either:

  a) keep these counts identical (preferred), OR
  b) re-run the pipeline and update the golden file consciously.

This protects against silent regressions (e.g. a quality-gate tweak that
accidentally drops more posts than intended).
"""
from __future__ import annotations

import json
import shutil
import sys
import unittest
import uuid
from pathlib import Path

# Make 'src' importable without packaging
REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

from src.replay.run_toy_pipeline import run_pipeline  # noqa: E402


# Use a project-local temp directory so tests do not depend on system
# temporary directory permissions (some Windows + sandboxed environments
# refuse access to %TEMP%).
LOCAL_TMP = REPO_ROOT / "tests" / "tmp"


def _make_tmpdir() -> Path:
    LOCAL_TMP.mkdir(parents=True, exist_ok=True)
    d = LOCAL_TMP / f"e2e_{uuid.uuid4().hex[:8]}"
    d.mkdir()
    return d


def _rm_tmpdir(p: Path) -> None:
    if p.exists():
        shutil.rmtree(p, ignore_errors=True)


class PipelineE2ETest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.expected = json.loads(
            (REPO_ROOT / "fixtures" / "toy_expected_outputs.json").read_text(encoding="utf-8")
        )

    def setUp(self):
        self.tmpdir = _make_tmpdir()

    def tearDown(self):
        _rm_tmpdir(self.tmpdir)

    def test_counts_match_golden(self):
        manifest = run_pipeline(
            fixture_path=REPO_ROOT / "fixtures" / "toy_raw_posts.jsonl",
            output_dir=self.tmpdir,
            quiet=True,
        )
        for key, expected_val in self.expected["expected_counts"].items():
            self.assertEqual(
                manifest.counts[key], expected_val,
                f"Count mismatch on '{key}': "
                f"expected {expected_val}, got {manifest.counts[key]}. "
                f"If this change is intentional, regenerate "
                f"fixtures/toy_expected_outputs.json."
            )

    def test_all_invariants_pass(self):
        manifest = run_pipeline(
            fixture_path=REPO_ROOT / "fixtures" / "toy_raw_posts.jsonl",
            output_dir=self.tmpdir,
            quiet=True,
        )
        for inv_name, inv_value in manifest.invariants.items():
            self.assertTrue(inv_value, f"Invariant {inv_name} failed")

    def test_manifest_has_required_fields(self):
        manifest = run_pipeline(
            fixture_path=REPO_ROOT / "fixtures" / "toy_raw_posts.jsonl",
            output_dir=self.tmpdir,
            quiet=True,
        )
        self.assertTrue(manifest.run_id, "run_id must be populated")
        self.assertTrue(manifest.started_at, "started_at must be populated")
        self.assertTrue(manifest.finished_at, "finished_at must be populated")
        self.assertIn("raw_posts", manifest.counts)
        self.assertIsInstance(manifest.warnings, list)


class InvariantI2RealCheckTest(unittest.TestCase):
    """The I2 invariant (quality_count <= raw_count) must actually verify the
    relationship — not be a tautology. Verify by calling the verifier
    directly with synthetic inputs where quality > raw.
    """

    def test_I2_true_when_quality_le_raw(self):
        from src.replay.run_toy_pipeline import _verify_invariants
        invariants, warnings = _verify_invariants(raw_count=10, quality=[1] * 7,
                                                   intents=[], clusters=[])
        self.assertTrue(invariants["I2_quality_le_raw"])

    def test_I2_false_when_quality_gt_raw(self):
        from src.replay.run_toy_pipeline import _verify_invariants
        invariants, warnings = _verify_invariants(raw_count=3, quality=[1] * 5,
                                                   intents=[], clusters=[])
        self.assertFalse(invariants["I2_quality_le_raw"],
                         "I2 must catch quality_count > raw_count "
                         "(was previously a tautology)")
        self.assertTrue(any("I2 violated" in w for w in warnings),
                        "I2 violation must surface in warnings")

    def test_I2_true_at_boundary(self):
        from src.replay.run_toy_pipeline import _verify_invariants
        invariants, _ = _verify_invariants(raw_count=5, quality=[1] * 5,
                                            intents=[], clusters=[])
        self.assertTrue(invariants["I2_quality_le_raw"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
