"""These checks can run with unittest even when third-party packages cannot load."""

import contextlib
import io
from pathlib import Path
import subprocess
import types
import unittest
from unittest.mock import Mock, patch

import startup_check


class StartupCheckTests(unittest.TestCase):
    def test_offloaded_files_stop_before_imports(self):
        with patch.object(startup_check, "find_offloaded_file", return_value=Path(".venv/offloaded.py")), patch.object(startup_check.subprocess, "run") as run, contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(startup_check.main(Path.cwd()), 1)
        run.assert_not_called()
        self.assertIn("Keep Downloaded", output.getvalue())

    def test_imports_have_timeout_and_success_path(self):
        with patch.object(startup_check, "find_offloaded_file", return_value=None), patch.object(startup_check.subprocess, "run", return_value=Mock(returncode=0)) as run, contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(startup_check.main(Path.cwd()), 0)
        self.assertEqual(run.call_args.kwargs["timeout"], 30)

    def test_timeout_returns_helpful_error(self):
        with patch.object(startup_check, "find_offloaded_file", return_value=None), patch.object(startup_check.subprocess, "run", side_effect=subprocess.TimeoutExpired("python", 30)), contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(startup_check.main(Path.cwd()), 1)
        self.assertIn("timed out", output.getvalue())

    def test_failed_import_is_reported_without_raw_exception(self):
        with patch.object(startup_check, "find_offloaded_file", return_value=None), patch.object(startup_check.subprocess, "run", return_value=Mock(returncode=1)), contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(startup_check.main(Path.cwd()), 1)
        self.assertIn("dependency could not load", output.getvalue())

    def test_dataless_metadata_detected_without_opening_contents(self):
        with patch.object(Path, "stat", return_value=types.SimpleNamespace(st_flags=0)), patch.object(startup_check.os, "walk", return_value=[(".venv", [], ["package.py"])]), patch.object(Path, "lstat", return_value=types.SimpleNamespace(st_flags=startup_check.SF_DATALESS)):
            self.assertEqual(startup_check.find_offloaded_file(Path(".venv")), Path(".venv/package.py"))


if __name__ == "__main__":
    unittest.main()
