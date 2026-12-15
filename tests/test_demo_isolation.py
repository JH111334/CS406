"""Verify the CS406 demo package and local corpus selection."""

from pathlib import Path
import sys
import unittest
from tempfile import TemporaryDirectory
from unittest.mock import patch

SRC = Path(__file__).resolve().parents[1] / "SourceCode" / "demo_ui" / "src"


class DemoIsolationTests(unittest.TestCase):
    """Validate current schema guards and data-root handling."""

    def test_versions(self) -> None:
        with patch.object(sys, "path", [str(SRC), *sys.path]):
            from cs406_visual_retrieval.versions import matches_version
            from cs406_visual_retrieval.retrieval.b2_handoff import SCHEMA

        self.assertTrue(matches_version(SCHEMA, "cs406-b2-handoff-index-v1"))
        self.assertFalse(matches_version(None, SCHEMA))
        self.assertFalse(matches_version(SCHEMA + "0", SCHEMA))

    def test_corpus(self) -> None:
        with patch.object(sys, "path", [str(SRC), *sys.path]):
            from cs406_visual_retrieval.ui.live_retrieval import discover_corpus_zip

        with TemporaryDirectory() as folder:
            root = Path(folder)
            archive = root / "corpus.zip"
            archive.touch()
            with patch.dict("os.environ", {"CS406_CORPUS_ZIP": str(archive)}):
                self.assertEqual(discover_corpus_zip(root), archive)
            with patch.dict("os.environ", {"CS406_CORPUS_ZIP": ""}):
                self.assertIsNone(discover_corpus_zip(root))
