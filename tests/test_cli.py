"""Tests for SenseWave CLI module."""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sensewave.cli import SenseWaveCLI


class TestCLI(unittest.TestCase):
    """Test CLI argument parsing and basic commands."""

    def setUp(self):
        self.cli = SenseWaveCLI()

    def test_build_parser(self):
        """Test parser creation."""
        parser = self.cli.build_parser()
        self.assertIsNotNone(parser)

    def test_version(self):
        """Test version command."""
        result = self.cli.run(["--version"])
        self.assertEqual(result, 0)

    def test_no_command(self):
        """Test no command shows help."""
        result = self.cli.run([])
        self.assertEqual(result, 0)

    def test_scan_simulated(self):
        """Test scan command in simulated mode."""
        try:
            result = self.cli.run(["scan", "--config", "/tmp/nonexistent.json"])
        except SystemExit:
            result = 2
        self.assertIn(result, [0, 2])

    def test_scan_json(self):
        """Test scan with JSON output."""
        try:
            result = self.cli.run(["scan", "--json", "--config", "/tmp/nonexistent.json"])
        except SystemExit:
            result = 2
        self.assertIn(result, [0, 2])

    def test_detect(self):
        """Test detect command."""
        try:
            result = self.cli.run(["detect", "--config", "/tmp/nonexistent.json"])
        except SystemExit:
            result = 2
        self.assertIn(result, [0, 2])

    def test_config_show(self):
        """Test config show command."""
        try:
            result = self.cli.run(["config", "show", "--config", "/tmp/nonexistent.json"])
        except SystemExit:
            result = 2
        self.assertIn(result, [0, 2])

    def test_config_validate(self):
        """Test config validate command."""
        try:
            result = self.cli.run(["config", "validate", "--config", "/tmp/nonexistent.json"])
        except SystemExit:
            result = 2
        self.assertIn(result, [0, 2])

    def test_alert_list(self):
        """Test alert list command."""
        try:
            result = self.cli.run(["alert", "list", "--config", "/tmp/nonexistent.json"])
        except SystemExit:
            result = 2
        self.assertIn(result, [0, 2])

    def test_fingerprint_list(self):
        """Test fingerprint list command."""
        try:
            result = self.cli.run(["fingerprint", "list", "--config", "/tmp/nonexistent.json"])
        except SystemExit:
            result = 2
        self.assertIn(result, [0, 2])

    def test_report(self):
        """Test report command."""
        try:
            result = self.cli.run(["report", "--config", "/tmp/nonexistent.json"])
        except SystemExit:
            result = 2
        self.assertIn(result, [0, 2])

    def test_export(self):
        """Test export command."""
        try:
            result = self.cli.run(["export", "--config", "/tmp/nonexistent.json"])
        except SystemExit:
            result = 2
        self.assertIn(result, [0, 2])


if __name__ == "__main__":
    unittest.main()
