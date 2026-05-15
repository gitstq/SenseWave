"""Tests for SenseWave utility module."""

import math
import os
import sys
import time
import unittest

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sensewave.utils import (
    ActivityLevel,
    Color,
    DeviceInfo,
    Event,
    ExponentialSmoothing,
    Location,
    MovingAverage,
    SignalBuffer,
    SignalSample,
    Style,
    VitalSigns,
    calculate_percentile,
    calculate_stddev,
    calculate_variance,
    clamp,
    colored,
    format_duration,
    format_timestamp,
    low_pass_filter,
    normalize,
    parse_duration,
    peak_detect,
    print_table,
    rssi_to_distance,
    rssi_to_quality,
    zero_crossing_rate,
)


class TestSignalSample(unittest.TestCase):
    """Test SignalSample dataclass."""

    def test_creation(self):
        """Test SignalSample creation."""
        sample = SignalSample(bssid="AA:BB:CC:DD:EE:FF", ssid="TestWiFi", rssi=-55.0)
        self.assertEqual(sample.bssid, "AA:BB:CC:DD:EE:FF")
        self.assertEqual(sample.ssid, "TestWiFi")
        self.assertEqual(sample.rssi, -55.0)
        self.assertIsNotNone(sample.timestamp)

    def test_to_dict(self):
        """Test SignalSample serialization."""
        sample = SignalSample(bssid="AA:BB:CC:DD:EE:FF", ssid="Test", rssi=-60.0)
        d = sample.to_dict()
        self.assertEqual(d["bssid"], "AA:BB:CC:DD:EE:FF")
        self.assertEqual(d["rssi"], -60.0)

    def test_from_dict(self):
        """Test SignalSample deserialization."""
        data = {"bssid": "AA:BB:CC:DD:EE:FF", "ssid": "Test", "rssi": -60.0}
        sample = SignalSample.from_dict(data)
        self.assertEqual(sample.bssid, "AA:BB:CC:DD:EE:FF")
        self.assertEqual(sample.rssi, -60.0)


class TestMovingAverage(unittest.TestCase):
    """Test MovingAverage filter."""

    def test_basic(self):
        """Test basic moving average."""
        ma = MovingAverage(window_size=3)
        self.assertAlmostEqual(ma.update(10.0), 10.0)
        self.assertAlmostEqual(ma.update(20.0), 15.0)
        self.assertAlmostEqual(ma.update(30.0), 20.0)

    def test_window_overflow(self):
        """Test that old values are dropped when window is exceeded."""
        ma = MovingAverage(window_size=3)
        ma.update(1.0)
        ma.update(2.0)
        ma.update(3.0)
        ma.update(4.0)
        self.assertAlmostEqual(ma.get_average(), 9.0 / 3.0)

    def test_reset(self):
        """Test reset."""
        ma = MovingAverage(window_size=3)
        ma.update(10.0)
        ma.reset()
        self.assertIsNone(ma.get_average())

    def test_invalid_window(self):
        """Test invalid window size."""
        with self.assertRaises(ValueError):
            MovingAverage(window_size=0)


class TestExponentialSmoothing(unittest.TestCase):
    """Test ExponentialSmoothing filter."""

    def test_basic(self):
        """Test basic exponential smoothing."""
        es = ExponentialSmoothing(alpha=0.5)
        result = es.update(10.0)
        self.assertAlmostEqual(result, 10.0)
        result = es.update(20.0)
        self.assertAlmostEqual(result, 15.0)

    def test_alpha_bounds(self):
        """Test alpha bounds."""
        with self.assertRaises(ValueError):
            ExponentialSmoothing(alpha=1.5)
        with self.assertRaises(ValueError):
            ExponentialSmoothing(alpha=-0.1)

    def test_reset(self):
        """Test reset."""
        es = ExponentialSmoothing(alpha=0.3)
        es.update(10.0)
        es.reset()
        self.assertIsNone(es.get_smoothed())


class TestSignalBuffer(unittest.TestCase):
    """Test SignalBuffer."""

    def test_add_and_get(self):
        """Test adding and retrieving samples."""
        buf = SignalBuffer(max_size=100)
        sample = SignalSample(bssid="AA:BB:CC:DD:EE:FF", ssid="Test", rssi=-55.0)
        buf.add(sample)
        latest = buf.get_latest("AA:BB:CC:DD:EE:FF")
        self.assertIsNotNone(latest)
        self.assertEqual(latest.rssi, -55.0)

    def test_get_history(self):
        """Test getting historical samples."""
        buf = SignalBuffer(max_size=100)
        for i in range(10):
            sample = SignalSample(bssid="AA:BB:CC:DD:EE:FF", ssid="Test", rssi=-50.0 - i, timestamp=time.time() - (10 - i))
            buf.add(sample)
        history = buf.get_history("AA:BB:CC:DD:EE:FF")
        self.assertEqual(len(history), 10)

    def test_get_rssi_series(self):
        """Test getting RSSI series."""
        buf = SignalBuffer(max_size=100)
        for i in range(5):
            buf.add(SignalSample(bssid="AA:BB:CC:DD:EE:FF", ssid="Test", rssi=-50.0 - i))
        series = buf.get_rssi_series("AA:BB:CC:DD:EE:FF")
        self.assertEqual(len(series), 5)
        self.assertEqual(series[0], -50.0)

    def test_clear(self):
        """Test clearing buffer."""
        buf = SignalBuffer(max_size=100)
        buf.add(SignalSample(bssid="AA:BB:CC:DD:EE:FF", ssid="Test", rssi=-50.0))
        buf.clear()
        self.assertEqual(buf.total_samples, 0)


class TestMathUtilities(unittest.TestCase):
    """Test math utility functions."""

    def test_rssi_to_distance(self):
        """Test RSSI to distance conversion."""
        d = rssi_to_distance(-40)
        self.assertGreater(d, 0)
        d_weak = rssi_to_distance(-80)
        d_strong = rssi_to_distance(-30)
        self.assertGreater(d_weak, d_strong)

    def test_rssi_to_quality(self):
        """Test RSSI to quality conversion."""
        self.assertEqual(rssi_to_quality(-30), 100)
        self.assertGreater(rssi_to_quality(-50), rssi_to_quality(-80))

    def test_calculate_variance(self):
        """Test variance calculation."""
        self.assertEqual(calculate_variance([1, 2, 3]), 1.0)
        self.assertEqual(calculate_variance([5]), 0.0)

    def test_calculate_stddev(self):
        """Test standard deviation calculation."""
        self.assertAlmostEqual(calculate_stddev([2, 4, 4, 4, 5, 5, 7, 9]), 2.0, places=0)

    def test_calculate_percentile(self):
        """Test percentile calculation."""
        values = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10]
        p50 = calculate_percentile(values, 50)
        self.assertAlmostEqual(p50, 5.5, places=0)

    def test_clamp(self):
        """Test clamping."""
        self.assertEqual(clamp(5, 0, 10), 5)
        self.assertEqual(clamp(-5, 0, 10), 0)
        self.assertEqual(clamp(15, 0, 10), 10)

    def test_normalize(self):
        """Test normalization."""
        result = normalize([0, 5, 10])
        self.assertAlmostEqual(result[0], 0.0)
        self.assertAlmostEqual(result[2], 1.0)
        self.assertAlmostEqual(result[1], 0.5)

    def test_low_pass_filter(self):
        """Test low-pass filter."""
        result = low_pass_filter(10.0, 5.0, 0.5)
        self.assertAlmostEqual(result, 7.5)

    def test_peak_detect(self):
        """Test peak detection."""
        values = [1, 3, 2, 5, 4, 6, 3]
        peaks = peak_detect(values, threshold=2.0)
        self.assertIn(1, peaks)  # value 3
        self.assertIn(3, peaks)  # value 5

    def test_zero_crossing_rate(self):
        """Test zero-crossing rate."""
        values = [1, -1, 1, -1, 1]
        zcr = zero_crossing_rate(values)
        self.assertGreater(zcr, 0)


class TestTimeUtilities(unittest.TestCase):
    """Test time utility functions."""

    def test_format_timestamp(self):
        """Test timestamp formatting."""
        result = format_timestamp(0)
        self.assertIsInstance(result, str)
        self.assertGreater(len(result), 0)

    def test_format_duration(self):
        """Test duration formatting."""
        self.assertIn("1h", format_duration(3600))
        self.assertIn("30s", format_duration(30))
        self.assertIn("1m", format_duration(60))

    def test_parse_duration(self):
        """Test duration parsing."""
        self.assertAlmostEqual(parse_duration("1h"), 3600)
        self.assertAlmostEqual(parse_duration("30m"), 1800)
        self.assertAlmostEqual(parse_duration("45s"), 45)
        self.assertAlmostEqual(parse_duration("1h30m"), 5400)

    def test_parse_duration_invalid(self):
        """Test invalid duration parsing."""
        with self.assertRaises(ValueError):
            parse_duration("abc")


class TestDataStructures(unittest.TestCase):
    """Test data structure classes."""

    def test_device_info(self):
        """Test DeviceInfo."""
        dev = DeviceInfo(bssid="AA:BB:CC:DD:EE:FF", ssid="Test", rssi=-50.0)
        self.assertEqual(dev.bssid, "AA:BB:CC:DD:EE:FF")
        self.assertGreater(dev.signal_quality, 0)

    def test_device_info_update(self):
        """Test DeviceInfo update."""
        dev = DeviceInfo(bssid="AA:BB:CC:DD:EE:FF", rssi=-50.0)
        dev.update(-60.0)
        self.assertEqual(dev.rssi, -60.0)
        self.assertEqual(dev.sample_count, 1)

    def test_location(self):
        """Test Location."""
        loc1 = Location(x=0, y=0)
        loc2 = Location(x=3, y=4)
        self.assertAlmostEqual(loc1.distance_to(loc2), 5.0)

    def test_activity_level(self):
        """Test ActivityLevel."""
        al = ActivityLevel.from_intensity(0.05)
        self.assertEqual(al.level, "stationary")
        al = ActivityLevel.from_intensity(0.5)
        self.assertEqual(al.level, "moderate")

    def test_vital_signs(self):
        """Test VitalSigns."""
        vs = VitalSigns(respiratory_rate=16.0, heart_rate=72.0, is_valid=True)
        d = vs.to_dict()
        self.assertEqual(d["respiratory_rate"], 16.0)

    def test_event(self):
        """Test Event."""
        event = Event(event_type="test", description="Test event", severity="info")
        d = event.to_dict()
        self.assertEqual(d["event_type"], "test")


class TestColored(unittest.TestCase):
    """Test colored output function."""

    def test_colored(self):
        """Test colored function returns string."""
        result = colored("test", Color.RED)
        self.assertIn("test", result)

    def test_style(self):
        """Test style enum."""
        result = colored("test", Style.OK)
        self.assertIn("test", result)


if __name__ == "__main__":
    unittest.main()
