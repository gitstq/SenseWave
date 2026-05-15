"""Tests for SenseWave spatial analyzer, vital estimator, event detector, data manager, and report generator."""

import json
import os
import sys
import tempfile
import time
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sensewave.utils import (
    ActivityLevel,
    Event,
    SignalBuffer,
    SignalSample,
    VitalSigns,
)
from sensewave.spatial_analyzer import (
    EnvironmentBaseline,
    SignalFingerprint,
    SpatialAnalyzer,
)
from sensewave.vital_estimator import VitalEstimator, VitalHistory
from sensewave.event_detector import AlertRule, EventDetector
from sensewave.data_manager import DataManager
from sensewave.report_generator import (
    ASCIIChart,
    ActivityTimeline,
    HTMLReportGenerator,
    ReportGenerator,
)


# ============================================================================
# Spatial Analyzer Tests
# ============================================================================

class TestEnvironmentBaseline(unittest.TestCase):
    """Test EnvironmentBaseline."""

    def test_creation(self):
        bl = EnvironmentBaseline(bssid="AA:BB:CC:DD:EE:FF", avg_rssi=-55.0)
        self.assertEqual(bl.bssid, "AA:BB:CC:DD:EE:FF")

    def test_to_dict(self):
        bl = EnvironmentBaseline(bssid="AA:BB:CC:DD:EE:FF", avg_rssi=-55.0)
        d = bl.to_dict()
        self.assertEqual(d["avg_rssi"], -55.0)

    def test_from_dict(self):
        data = {"bssid": "AA:BB:CC:DD:EE:FF", "avg_rssi": -55.0, "stddev_rssi": 1.5}
        bl = EnvironmentBaseline.from_dict(data)
        self.assertEqual(bl.avg_rssi, -55.0)


class TestSignalFingerprint(unittest.TestCase):
    """Test SignalFingerprint."""

    def test_creation(self):
        fp = SignalFingerprint(name="living_room", signals={"AA:BB:CC:DD:EE:FF": -55.0})
        self.assertEqual(fp.name, "living_room")

    def test_hash(self):
        fp = SignalFingerprint(name="test", signals={"AA:BB:CC:DD:EE:FF": -55.0})
        h = fp.compute_hash()
        self.assertIsInstance(h, str)
        self.assertEqual(len(h), 16)

    def test_distance(self):
        fp1 = SignalFingerprint(name="a", signals={"AA:BB:CC:DD:EE:FF": -55.0})
        fp2 = SignalFingerprint(name="b", signals={"AA:BB:CC:DD:EE:FF": -65.0})
        dist = fp1.distance_to(fp2)
        self.assertAlmostEqual(dist, 10.0)

    def test_distance_identical(self):
        fp1 = SignalFingerprint(name="a", signals={"AA:BB:CC:DD:EE:FF": -55.0})
        fp2 = SignalFingerprint(name="b", signals={"AA:BB:CC:DD:EE:FF": -55.0})
        dist = fp1.distance_to(fp2)
        self.assertAlmostEqual(dist, 0.0)

    def test_serialization(self):
        fp = SignalFingerprint(name="test", signals={"AA:BB:CC:DD:EE:FF": -55.0})
        d = fp.to_dict()
        fp2 = SignalFingerprint.from_dict(d)
        self.assertEqual(fp.name, fp2.name)


class TestSpatialAnalyzer(unittest.TestCase):
    """Test SpatialAnalyzer."""

    def _make_buffer(self, bssid="AA:BB:CC:DD:EE:FF", num_samples=30, base_rssi=-55.0, variance=2.0):
        """Helper to create a populated buffer."""
        buf = SignalBuffer(max_size=1000)
        for i in range(num_samples):
            import random
            rssi = base_rssi + random.gauss(0, variance)
            buf.add(SignalSample(bssid=bssid, ssid="Test", rssi=rssi, timestamp=time.time() - (num_samples - i)))
        return buf

    def test_presence_detection(self):
        analyzer = SpatialAnalyzer(min_samples_for_detection=5)
        buf = self._make_buffer(num_samples=20)
        presence = analyzer.detect_presence(buf)
        self.assertIsInstance(presence, dict)

    def test_activity_analysis(self):
        analyzer = SpatialAnalyzer(min_samples_for_detection=5)
        buf = self._make_buffer(num_samples=20, variance=5.0)
        activity = analyzer.analyze_activity(buf)
        self.assertIsInstance(activity, ActivityLevel)
        self.assertIn(activity.level, ActivityLevel.LEVELS)

    def test_calibration(self):
        analyzer = SpatialAnalyzer()
        analyzer.start_calibration()
        for i in range(60):
            analyzer.add_calibration_sample("AA:BB:CC:DD:EE:FF", -55.0 + i * 0.01)
        baselines = analyzer.finish_calibration()
        self.assertIn("AA:BB:CC:DD:EE:FF", baselines)
        self.assertTrue(analyzer.is_calibrated)

    def test_fingerprint_management(self):
        analyzer = SpatialAnalyzer()
        analyzer.start_fingerprint_recording("test_loc")
        for i in range(20):
            analyzer.add_fingerprint_sample("test_loc", "AA:BB:CC:DD:EE:FF", -55.0 + i * 0.1)
        fp = analyzer.save_fingerprint("test_loc", 1.0, 2.0)
        self.assertIsNotNone(fp)
        self.assertEqual(fp.name, "test_loc")

        fps = analyzer.list_fingerprints()
        self.assertEqual(len(fps), 1)

        result = analyzer.delete_fingerprint("test_loc")
        self.assertTrue(result)
        self.assertEqual(len(analyzer.list_fingerprints()), 0)

    def test_fingerprint_save_load(self):
        analyzer = SpatialAnalyzer()
        analyzer.start_fingerprint_recording("loc1")
        for i in range(20):
            analyzer.add_fingerprint_sample("loc1", "AA:BB:CC:DD:EE:FF", -55.0)
        analyzer.save_fingerprint("loc1")

        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            path = f.name
        try:
            analyzer.save_fingerprints(path)
            self.assertTrue(os.path.exists(path))

            analyzer2 = SpatialAnalyzer()
            result = analyzer2.load_fingerprints(path)
            self.assertTrue(result)
            self.assertEqual(len(analyzer2.list_fingerprints()), 1)
        finally:
            os.unlink(path)

    def test_signal_fusion(self):
        analyzer = SpatialAnalyzer()
        buf = self._make_buffer(num_samples=20)
        fusion = analyzer.fuse_signals(buf)
        self.assertIn("presence_score", fusion)
        self.assertIn("stability", fusion)
        self.assertIn("entropy", fusion)


# ============================================================================
# Vital Estimator Tests
# ============================================================================

class TestVitalEstimator(unittest.TestCase):
    """Test VitalEstimator."""

    def _make_buffer(self, num_samples=50, base_rssi=-55.0, periodic=True):
        buf = SignalBuffer(max_size=1000)
        import math
        for i in range(num_samples):
            if periodic:
                # Simulate breathing-like periodic signal
                rssi = base_rssi + 2.0 * math.sin(2 * math.pi * i / 10)
            else:
                rssi = base_rssi
            buf.add(SignalSample(bssid="AA:BB:CC:DD:EE:FF", ssid="Test", rssi=rssi,
                                 timestamp=time.time() - (num_samples - i) * 2))
        return buf

    def test_estimate(self):
        estimator = VitalEstimator(min_samples=10, analysis_window=120.0)
        buf = self._make_buffer(num_samples=50)
        vital = estimator.estimate(buf)
        self.assertIsInstance(vital, VitalSigns)

    def test_disabled(self):
        estimator = VitalEstimator(enabled=False)
        buf = self._make_buffer(num_samples=50)
        vital = estimator.estimate(buf)
        self.assertFalse(vital.is_valid)

    def test_insufficient_samples(self):
        estimator = VitalEstimator(min_samples=100)
        buf = self._make_buffer(num_samples=10)
        vital = estimator.estimate(buf)
        self.assertFalse(vital.is_valid)

    def test_history(self):
        estimator = VitalEstimator(min_samples=10, analysis_window=120.0)
        buf = self._make_buffer(num_samples=50)
        vital = VitalSigns(respiratory_rate=16.0, is_valid=True)
        estimator._history.add(vital)
        self.assertEqual(estimator._history.count, 1)


class TestVitalHistory(unittest.TestCase):
    """Test VitalHistory."""

    def test_add_and_trend(self):
        history = VitalHistory()
        for i in range(20):
            v = VitalSigns(respiratory_rate=16.0 + i * 0.1, is_valid=True)
            history.add(v)
        self.assertEqual(history.count, 20)
        trend = history.get_respiratory_trend()
        self.assertIn(trend, ["rising", "falling", "stable", "unknown"])


# ============================================================================
# Event Detector Tests
# ============================================================================

class TestEventDetector(unittest.TestCase):
    """Test EventDetector."""

    def test_initialization(self):
        detector = EventDetector()
        self.assertTrue(detector.enabled)
        self.assertEqual(detector.event_count, 0)

    def test_add_remove_rule(self):
        detector = EventDetector()
        rule = AlertRule(name="test_rule", condition="high_activity", threshold=0.5)
        detector.add_rule(rule)
        self.assertEqual(detector.rule_count, 1)
        self.assertTrue(detector.remove_rule("test_rule"))
        self.assertEqual(detector.rule_count, 0)

    def test_event_detection(self):
        detector = EventDetector()
        buf = SignalBuffer(max_size=100)
        for i in range(5):
            buf.add(SignalSample(bssid="AA:BB:CC:DD:EE:FF", ssid="Test", rssi=-55.0))
        events = detector.detect_events(buf)
        # Should at least detect device entry
        self.assertGreater(len(events), 0)

    def test_event_history(self):
        detector = EventDetector()
        event = Event(event_type="test", description="Test event")
        detector._add_event(event)
        self.assertEqual(detector.event_count, 1)
        recent = detector.get_recent_events()
        self.assertEqual(len(recent), 1)

    def test_statistics(self):
        detector = EventDetector()
        stats = detector.get_statistics()
        self.assertIn("total_events", stats)
        self.assertIn("rules_configured", stats)

    def test_alert_cooldown(self):
        detector = EventDetector(alert_cooldown=10.0)
        self.assertTrue(detector._can_alert("test"))
        detector._record_alert("test")
        self.assertFalse(detector._can_alert("test"))


# ============================================================================
# Data Manager Tests
# ============================================================================

class TestDataManager(unittest.TestCase):
    """Test DataManager."""

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()
        self.db_path = os.path.join(self.tmpdir, "test.db")

    def tearDown(self):
        import shutil
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_init(self):
        dm = DataManager(db_path=self.db_path)
        self.assertIsNotNone(dm)
        dm.close()

    def test_store_signal(self):
        dm = DataManager(db_path=self.db_path)
        sample = SignalSample(bssid="AA:BB:CC:DD:EE:FF", ssid="Test", rssi=-55.0)
        row_id = dm.store_signal_sample(sample)
        self.assertGreater(row_id, 0)
        dm.close()

    def test_store_and_retrieve_signals(self):
        dm = DataManager(db_path=self.db_path)
        for i in range(10):
            dm.store_signal_sample(
                SignalSample(bssid="AA:BB:CC:DD:EE:FF", ssid="Test", rssi=-50.0 - i)
            )
        samples = dm.get_signal_samples(bssid="AA:BB:CC:DD:EE:FF")
        self.assertEqual(len(samples), 10)
        dm.close()

    def test_store_event(self):
        dm = DataManager(db_path=self.db_path)
        event = Event(event_type="test", description="Test event", severity="info")
        row_id = dm.store_event(event)
        self.assertGreater(row_id, 0)

        events = dm.get_events()
        self.assertEqual(len(events), 1)
        dm.close()

    def test_store_vital(self):
        dm = DataManager(db_path=self.db_path)
        vital = VitalSigns(respiratory_rate=16.0, heart_rate=72.0, is_valid=True)
        row_id = dm.store_vital_signs(vital)
        self.assertGreater(row_id, 0)

        vitals = dm.get_vital_signs()
        self.assertEqual(len(vitals), 1)
        dm.close()

    def test_export_json(self):
        dm = DataManager(db_path=self.db_path)
        dm.store_signal_sample(SignalSample(bssid="AA:BB:CC:DD:EE:FF", ssid="Test", rssi=-55.0))
        content = dm.export_signal_data(format="json")
        data = json.loads(content)
        self.assertEqual(len(data), 1)
        dm.close()

    def test_export_csv(self):
        dm = DataManager(db_path=self.db_path)
        dm.store_signal_sample(SignalSample(bssid="AA:BB:CC:DD:EE:FF", ssid="Test", rssi=-55.0))
        content = dm.export_signal_data(format="csv")
        self.assertIn("bssid", content)
        dm.close()

    def test_export_to_file(self):
        dm = DataManager(db_path=self.db_path)
        dm.store_signal_sample(SignalSample(bssid="AA:BB:CC:DD:EE:FF", ssid="Test", rssi=-55.0))
        output_path = os.path.join(self.tmpdir, "export.json")
        result = dm.export_to_file(output_path, data_type="signals", format="json")
        self.assertTrue(result)
        self.assertTrue(os.path.exists(output_path))
        dm.close()

    def test_cleanup(self):
        dm = DataManager(db_path=self.db_path, retention_days=0)
        dm.store_signal_sample(SignalSample(bssid="AA:BB:CC:DD:EE:FF", ssid="Test", rssi=-55.0))
        counts = dm.cleanup_old_data(days=0)
        dm.close()

    def test_stats(self):
        dm = DataManager(db_path=self.db_path)
        dm.store_signal_sample(SignalSample(bssid="AA:BB:CC:DD:EE:FF", ssid="Test", rssi=-55.0))
        stats = dm.get_database_stats()
        self.assertEqual(stats["signal_samples_count"], 1)
        dm.close()

    def test_context_manager(self):
        with DataManager(db_path=self.db_path) as dm:
            dm.store_signal_sample(SignalSample(bssid="AA:BB:CC:DD:EE:FF", ssid="Test", rssi=-55.0))


# ============================================================================
# Report Generator Tests
# ============================================================================

class TestASCIIChart(unittest.TestCase):
    """Test ASCIIChart."""

    def test_line_chart(self):
        values = [1, 2, 3, 4, 5, 4, 3, 2, 1]
        chart = ASCIIChart.line_chart(values, title="Test Chart")
        self.assertIn("Test Chart", chart)
        self.assertIn("*", chart)

    def test_line_chart_empty(self):
        chart = ASCIIChart.line_chart([], title="Empty")
        self.assertIn("No data", chart)

    def test_bar_chart(self):
        values = [10, 20, 30]
        chart = ASCIIChart.bar_chart(values, labels=["A", "B", "C"])
        self.assertIn("A", chart)
        self.assertIn("B", chart)

    def test_gauge(self):
        gauge = ASCIIChart.gauge(75, max_val=100, label="Test")
        self.assertIn("Test", gauge)
        self.assertIn("75", gauge)

    def test_heatmap(self):
        data = [[1, 2, 3], [4, 5, 6], [7, 8, 9]]
        heatmap = ASCIIChart.heatmap(data, title="Heatmap")
        self.assertIn("Heatmap", heatmap)


class TestActivityTimeline(unittest.TestCase):
    """Test ActivityTimeline."""

    def test_render(self):
        activities = [
            ActivityLevel(level="stationary", intensity=0.05, timestamp=time.time() - i * 30)
            for i in range(10)
        ]
        timeline = ActivityTimeline.render(activities)
        self.assertIn("Activity Timeline", timeline)

    def test_render_empty(self):
        timeline = ActivityTimeline.render([])
        self.assertIn("No data", timeline)


class TestHTMLReportGenerator(unittest.TestCase):
    """Test HTMLReportGenerator."""

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()

    def tearDown(self):
        import shutil
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_generate_report(self):
        gen = HTMLReportGenerator(output_dir=self.tmpdir)
        filepath = gen.generate_report(
            signal_data=[{"bssid": "AA:BB:CC:DD:EE:FF", "rssi": -55, "ssid": "Test"}],
            events=[{"event_type": "test", "description": "Test event", "severity": "info", "timestamp": time.time()}],
            stats={"signal_samples_count": 1, "events_count": 1, "unique_devices": 1, "vital_signs_count": 0, "db_size_mb": 0.01},
        )
        self.assertIsNotNone(filepath)
        self.assertTrue(os.path.exists(filepath))

        with open(filepath, "r") as f:
            content = f.read()
        self.assertIn("<!DOCTYPE html>", content)
        self.assertIn("SenseWave", content)


class TestReportGenerator(unittest.TestCase):
    """Test ReportGenerator."""

    def test_terminal_report(self):
        gen = ReportGenerator(output_dir=tempfile.mkdtemp())
        report = gen.generate_terminal_report(
            signal_data=[{"bssid": "AA:BB:CC:DD:EE:FF", "rssi": -55, "ssid": "Test", "timestamp": time.time()}],
            events=[{"event_type": "test", "description": "Test", "severity": "info", "timestamp": time.time()}],
        )
        self.assertIn("SenseWave Report", report)


if __name__ == "__main__":
    unittest.main()
