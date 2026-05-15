"""Tests for SenseWave configuration module."""

import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sensewave.config import (
    AlertRulesConfig,
    ConfigManager,
    DataConfig,
    DashboardConfig,
    DEFAULT_CONFIG,
    EventConfig,
    GeneralConfig,
    ReportConfig,
    ScannerConfig,
    VitalConfig,
    AnalyzerConfig,
)
from sensewave.event_detector import AlertRule


class TestConfigManager(unittest.TestCase):
    """Test ConfigManager."""

    def setUp(self):
        """Set up test fixtures."""
        self.tmpdir = tempfile.mkdtemp()
        self.config_path = os.path.join(self.tmpdir, "test_config.json")

    def tearDown(self):
        """Clean up test fixtures."""
        import shutil
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_default_config(self):
        """Test default configuration exists."""
        self.assertIn("general", DEFAULT_CONFIG)
        self.assertIn("scanner", DEFAULT_CONFIG)
        self.assertIn("analyzer", DEFAULT_CONFIG)

    def test_create_manager(self):
        """Test creating ConfigManager."""
        cm = ConfigManager(self.config_path)
        self.assertIsNotNone(cm)

    def test_generate_default(self):
        """Test generating default config file."""
        cm = ConfigManager(self.config_path)
        result = cm.generate_default()
        self.assertTrue(result)
        self.assertTrue(os.path.exists(self.config_path))

    def test_load_config(self):
        """Test loading config from file."""
        cm = ConfigManager(self.config_path)
        cm.generate_default()

        # Modify and save
        cm.set("scanner", "scan_interval", 5.0)
        cm.save()

        # Load in new manager
        cm2 = ConfigManager(self.config_path)
        cm2.load()
        self.assertAlmostEqual(cm2.get("scanner", "scan_interval"), 5.0)

    def test_get_set(self):
        """Test get and set operations."""
        cm = ConfigManager(self.config_path)
        cm.set("scanner", "scan_interval", 3.0)
        self.assertAlmostEqual(cm.get("scanner", "scan_interval"), 3.0)

    def test_get_section(self):
        """Test getting a section."""
        cm = ConfigManager(self.config_path)
        section = cm.get_section("general")
        self.assertIn("log_level", section)

    def test_validate(self):
        """Test configuration validation."""
        cm = ConfigManager(self.config_path)
        errors = cm.validate()
        self.assertEqual(len(errors), 0)

    def test_validate_invalid(self):
        """Test validation with invalid values."""
        cm = ConfigManager(self.config_path)
        cm.set("scanner", "scan_interval", 0.0)
        errors = cm.validate()
        self.assertGreater(len(errors), 0)

    def test_typed_properties(self):
        """Test typed property accessors."""
        cm = ConfigManager(self.config_path)
        self.assertIsInstance(cm.general, GeneralConfig)
        self.assertIsInstance(cm.scanner, ScannerConfig)
        self.assertIsInstance(cm.analyzer, AnalyzerConfig)
        self.assertIsInstance(cm.vital, VitalConfig)
        self.assertIsInstance(cm.event, EventConfig)
        self.assertIsInstance(cm.data, DataConfig)
        self.assertIsInstance(cm.report, ReportConfig)
        self.assertIsInstance(cm.dashboard, DashboardConfig)
        self.assertIsInstance(cm.alert_rules, AlertRulesConfig)

    def test_data_dir(self):
        """Test data directory resolution."""
        cm = ConfigManager(self.config_path)
        data_dir = cm.get_data_dir()
        self.assertIsInstance(data_dir, str)
        self.assertTrue(os.path.isabs(data_dir))

    def test_merge_config(self):
        """Test config merge."""
        cm = ConfigManager(self.config_path)
        user_config = {"scanner": {"scan_interval": 10.0, "simulated_mode": True}}
        cm._merge_config(cm.config, user_config)
        self.assertAlmostEqual(cm.get("scanner", "scan_interval"), 10.0)
        self.assertTrue(cm.get("scanner", "simulated_mode"))


class TestAlertRule(unittest.TestCase):
    """Test AlertRule."""

    def test_creation(self):
        """Test AlertRule creation."""
        rule = AlertRule(name="test", condition="high_activity", threshold=0.5)
        self.assertEqual(rule.name, "test")
        self.assertTrue(rule.can_trigger())

    def test_trigger(self):
        """Test rule triggering."""
        rule = AlertRule(name="test", condition="high_activity", cooldown=0.0)
        rule.trigger()
        self.assertEqual(rule.trigger_count, 1)

    def test_cooldown(self):
        """Test cooldown."""
        rule = AlertRule(name="test", condition="high_activity", cooldown=100.0)
        rule.trigger()
        self.assertFalse(rule.can_trigger())

    def test_to_dict(self):
        """Test serialization."""
        rule = AlertRule(name="test", condition="high_activity")
        d = rule.to_dict()
        self.assertEqual(d["name"], "test")

    def test_from_dict(self):
        """Test deserialization."""
        data = {"name": "test", "condition": "high_activity", "threshold": 0.5}
        rule = AlertRule.from_dict(data)
        self.assertEqual(rule.name, "test")
        self.assertAlmostEqual(rule.threshold, 0.5)


if __name__ == "__main__":
    unittest.main()
