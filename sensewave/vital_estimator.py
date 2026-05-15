"""
SenseWave - Vital Signs Estimator Module
生命体征估算模块 - 基于WiFi信号变化实现呼吸频率和心率的简化估算，
包含活动状态噪声过滤和历史趋势分析。
"""

import logging
import math
import time
from collections import deque
from dataclasses import dataclass, field
from typing import Any, Deque, Dict, List, Optional, Tuple

from .utils import (
    ActivityLevel,
    SignalBuffer,
    SignalSample,
    VitalSigns,
    calculate_stddev,
    calculate_variance,
    clamp,
    low_pass_filter,
    peak_detect,
    setup_logger,
    zero_crossing_rate,
)

logger = setup_logger("sensewave.vital")


# ============================================================================
# Vital Signs History
# ============================================================================

@dataclass
class VitalHistory:
    """Historical vital signs data for trend analysis."""
    respiratory_rates: Deque[float] = field(default_factory=lambda: deque(maxlen=100))
    heart_rates: Deque[float] = field(default_factory=lambda: deque(maxlen=100))
    timestamps: Deque[float] = field(default_factory=lambda: deque(maxlen=100))
    confidence_scores: Deque[float] = field(default_factory=lambda: deque(maxlen=100))

    def add(self, vital: VitalSigns) -> None:
        """Add a vital signs reading to history.

        Args:
            vital: VitalSigns reading.
        """
        self.timestamps.append(vital.timestamp)
        self.confidence_scores.append(
            (vital.respiratory_confidence + vital.heart_confidence) / 2.0
        )
        if vital.respiratory_rate is not None:
            self.respiratory_rates.append(vital.respiratory_rate)
        if vital.heart_rate is not None:
            self.heart_rates.append(vital.heart_rate)

    def get_trend(self, data: Deque[float], window: int = 10) -> str:
        """Get trend direction for a series of values.

        Args:
            data: Deque of values.
            window: Number of recent values to consider.

        Returns:
            Trend string: 'rising', 'falling', 'stable', or 'unknown'.
        """
        if len(data) < window:
            return "unknown"

        recent = list(data)[-window:]
        first_half = recent[:window // 2]
        second_half = recent[window // 2:]

        avg_first = sum(first_half) / len(first_half)
        avg_second = sum(second_half) / len(second_half)

        diff = avg_second - avg_first
        threshold = max(1.0, avg_first * 0.05)  # 5% threshold

        if diff > threshold:
            return "rising"
        elif diff < -threshold:
            return "falling"
        else:
            return "stable"

    def get_respiratory_trend(self) -> str:
        """Get respiratory rate trend.

        Returns:
            Trend string.
        """
        return self.get_trend(self.respiratory_rates)

    def get_heart_trend(self) -> str:
        """Get heart rate trend.

        Returns:
            Trend string.
        """
        return self.get_trend(self.heart_rates)

    def get_average_respiratory(self, window: int = 10) -> Optional[float]:
        """Get average respiratory rate over recent window.

        Args:
            window: Number of recent values.

        Returns:
            Average respiratory rate or None.
        """
        if len(self.respiratory_rates) < window:
            return None
        recent = list(self.respiratory_rates)[-window:]
        return sum(recent) / len(recent)

    def get_average_heart(self, window: int = 10) -> Optional[float]:
        """Get average heart rate over recent window.

        Args:
            window: Number of recent values.

        Returns:
            Average heart rate or None.
        """
        if len(self.heart_rates) < window:
            return None
        recent = list(self.heart_rates)[-window:]
        return sum(recent) / len(recent)

    @property
    def count(self) -> int:
        """Number of readings in history."""
        return len(self.timestamps)


# ============================================================================
# Signal Preprocessing
# ============================================================================

class VitalSignalPreprocessor:
    """Preprocess WiFi signals for vital signs extraction."""

    def __init__(self, noise_threshold: float = 0.5):
        """Initialize preprocessor.

        Args:
            noise_threshold: Threshold for noise detection.
        """
        self.noise_threshold = noise_threshold
        self._prev_filtered: Optional[float] = None
        self._filter_alpha = 0.2  # Low-pass filter coefficient

    def preprocess(self, values: List[float], activity_level: Optional[ActivityLevel] = None) -> List[float]:
        """Preprocess signal values for vital signs analysis.

        Applies low-pass filtering and activity-based noise reduction.

        Args:
            values: Raw RSSI values.
            activity_level: Current activity level for adaptive filtering.

        Returns:
            Preprocessed signal values.
        """
        if not values:
            return []

        # Adaptive filter based on activity
        if activity_level:
            if activity_level.level == "vigorous":
                alpha = 0.1  # Strong filtering for high activity
            elif activity_level.level == "moderate":
                alpha = 0.15
            elif activity_level.level == "light":
                alpha = 0.2
            else:
                alpha = 0.25  # Lighter filtering when stationary
        else:
            alpha = self._filter_alpha

        # Apply low-pass filter
        filtered = []
        prev = values[0]
        for val in values[1:]:
            prev = low_pass_filter(val, prev, alpha)
            filtered.append(prev)

        # Remove outliers (values beyond 3 standard deviations)
        if len(filtered) >= 3:
            import statistics
            mean = statistics.mean(filtered)
            stddev = statistics.stdev(filtered) if len(filtered) >= 2 else 1.0
            if stddev > 0:
                filtered = [v for v in filtered if abs(v - mean) <= 3 * stddev]

        # Detrend: remove linear trend
        if len(filtered) >= 2:
            filtered = self._detrend(filtered)

        return filtered

    @staticmethod
    def _detrend(values: List[float]) -> List[float]:
        """Remove linear trend from signal values.

        Args:
            values: Input signal values.

        Returns:
            Detrended values.
        """
        n = len(values)
        if n < 2:
            return values

        x_mean = (n - 1) / 2.0
        y_mean = sum(values) / n

        num = sum((i - x_mean) * (v - y_mean) for i, v in enumerate(values))
        den = sum((i - x_mean) ** 2 for i in range(n))

        if den == 0:
            return values

        slope = num / den
        detrended = [v - (slope * (i - x_mean) + y_mean) for i, v in enumerate(values)]
        return detrended


# ============================================================================
# Vital Signs Estimator
# ============================================================================

class VitalEstimator:
    """Estimate vital signs (respiratory rate, heart rate) from WiFi signal analysis.

    Uses simplified algorithms based on RSSI signal periodicity analysis.
    """

    # Normal vital sign ranges
    RESPIRATORY_RANGE = (12, 25)  # breaths per minute
    HEART_RATE_RANGE = (50, 120)  # beats per minute

    def __init__(
        self,
        enabled: bool = True,
        respiratory_rate_range: Optional[List[float]] = None,
        heart_rate_range: Optional[List[float]] = None,
        analysis_window: float = 60.0,
        min_samples: int = 30,
        noise_threshold: float = 0.5,
        update_interval: float = 5.0,
    ):
        """Initialize vital signs estimator.

        Args:
            enabled: Whether estimation is enabled.
            respiratory_rate_range: Expected respiratory rate range [min, max].
            heart_rate_range: Expected heart rate range [min, max].
            analysis_window: Time window for analysis in seconds.
            min_samples: Minimum samples required for analysis.
            noise_threshold: Noise detection threshold.
            update_interval: Minimum interval between updates in seconds.
        """
        self.enabled = enabled
        self.respiratory_rate_range = tuple(respiratory_rate_range or list(self.RESPIRATORY_RANGE))
        self.heart_rate_range = tuple(heart_rate_range or list(self.HEART_RATE_RANGE))
        self.analysis_window = analysis_window
        self.min_samples = min_samples
        self.noise_threshold = noise_threshold
        self.update_interval = update_interval

        self._preprocessor = VitalSignalPreprocessor(noise_threshold)
        self._history = VitalHistory()
        self._last_estimate: Optional[VitalSigns] = None
        self._last_update_time: float = 0.0

        logger.info("VitalEstimator initialized")

    def estimate(
        self,
        buffer: SignalBuffer,
        activity_level: Optional[ActivityLevel] = None,
    ) -> VitalSigns:
        """Estimate vital signs from current signal data.

        Args:
            buffer: SignalBuffer containing recent signal data.
            activity_level: Current activity level for noise adaptation.

        Returns:
            VitalSigns estimation result.
        """
        now = time.time()

        # Rate limiting
        if now - self._last_update_time < self.update_interval:
            if self._last_estimate:
                return self._last_estimate

        if not self.enabled:
            return VitalSigns(is_valid=False)

        # Collect signal data from all devices
        all_values: List[float] = []
        bssids = buffer.get_all_bssids()

        for bssid in bssids:
            history = buffer.get_rssi_series(bssid, duration=self.analysis_window)
            all_values.extend(history)

        if len(all_values) < self.min_samples:
            logger.debug(f"Insufficient samples for vital estimation: {len(all_values)}")
            return VitalSigns(is_valid=False)

        # Check if activity is too high for reliable estimation
        if activity_level and activity_level.level in ("moderate", "vigorous"):
            logger.debug("Activity too high for reliable vital estimation")
            return VitalSigns(
                is_valid=False,
                timestamp=now,
            )

        # Preprocess signals
        preprocessed = self._preprocessor.preprocess(all_values, activity_level)

        if len(preprocessed) < self.min_samples:
            return VitalSigns(is_valid=False, timestamp=now)

        # Estimate respiratory rate
        resp_rate, resp_conf = self._estimate_respiratory_rate(preprocessed)

        # Estimate heart rate
        heart_rate, heart_conf = self._estimate_heart_rate(preprocessed)

        vital = VitalSigns(
            respiratory_rate=resp_rate,
            heart_rate=heart_rate,
            respiratory_confidence=resp_conf,
            heart_confidence=heart_conf,
            timestamp=now,
            is_valid=(resp_conf > 0.3 or heart_conf > 0.3),
        )

        self._last_estimate = vital
        self._last_update_time = now
        self._history.add(vital)

        return vital

    def _estimate_respiratory_rate(self, values: List[float]) -> Tuple[Optional[float], float]:
        """Estimate respiratory rate from signal values.

        Uses peak detection on the preprocessed signal to find breathing frequency.

        Args:
            values: Preprocessed signal values.

        Returns:
            Tuple of (estimated_rate, confidence).
        """
        if len(values) < self.min_samples:
            return None, 0.0

        # Calculate the sampling interval (assume ~2 second intervals)
        # In real implementation, this would be derived from actual timestamps
        sample_interval = self.analysis_window / len(values)

        # Find peaks in the signal
        threshold = self.noise_threshold
        peaks = peak_detect(values, threshold)

        if len(peaks) < 2:
            # Try zero-crossing method as fallback
            zcr = zero_crossing_rate(values)
            # Convert zero-crossing rate to frequency
            estimated_freq = zcr / (2.0 * sample_interval) if sample_interval > 0 else 0
            rate = estimated_freq * 60.0  # Convert to per-minute
        else:
            # Calculate average peak interval
            intervals = []
            for i in range(1, len(peaks)):
                interval = (peaks[i] - peaks[i - 1]) * sample_interval
                if interval > 0:
                    intervals.append(interval)

            if not intervals:
                return None, 0.0

            avg_interval = sum(intervals) / len(intervals)
            if avg_interval <= 0:
                return None, 0.0

            # Convert to breaths per minute
            rate = 60.0 / avg_interval

        # Validate against expected range
        if self.respiratory_rate_range[0] <= rate <= self.respiratory_rate_range[1]:
            confidence = clamp(1.0 - abs(rate - 16.0) / 20.0, 0.3, 0.9)
            return round(rate, 1), confidence
        else:
            # Try to clamp to range
            clamped = clamp(rate, self.respiratory_rate_range[0], self.respiratory_rate_range[1])
            confidence = 0.2  # Low confidence for out-of-range values
            return round(clamped, 1), confidence

    def _estimate_heart_rate(self, values: List[float]) -> Tuple[Optional[float], float]:
        """Estimate heart rate from signal amplitude variations.

        Uses higher-frequency component analysis for heart rate estimation.

        Args:
            values: Preprocessed signal values.

        Returns:
            Tuple of (estimated_rate, confidence).
        """
        if len(values) < self.min_samples:
            return None, 0.0

        # Heart rate is typically higher frequency than breathing
        # We look at the derivative of the signal to capture faster variations
        derivatives = []
        for i in range(1, len(values)):
            derivatives.append(values[i] - values[i - 1])

        if len(derivatives) < 10:
            return None, 0.0

        # Smooth the derivatives
        smoothed = []
        alpha = 0.3
        prev = derivatives[0]
        for d in derivatives[1:]:
            prev = low_pass_filter(d, prev, alpha)
            smoothed.append(prev)

        if not smoothed:
            return None, 0.0

        sample_interval = self.analysis_window / len(values)

        # Find peaks in the derivative signal
        threshold = self.noise_threshold * 0.5
        peaks = peak_detect(smoothed, threshold)

        if len(peaks) < 3:
            # Fallback: use zero-crossing rate on derivatives
            zcr = zero_crossing_rate(smoothed)
            estimated_freq = zcr / (2.0 * sample_interval) if sample_interval > 0 else 0
            rate = estimated_freq * 60.0
        else:
            intervals = []
            for i in range(1, len(peaks)):
                interval = (peaks[i] - peaks[i - 1]) * sample_interval
                if interval > 0:
                    intervals.append(interval)

            if not intervals:
                return None, 0.0

            avg_interval = sum(intervals) / len(intervals)
            if avg_interval <= 0:
                return None, 0.0

            rate = 60.0 / avg_interval

        # Validate against expected range
        if self.heart_rate_range[0] <= rate <= self.heart_rate_range[1]:
            confidence = clamp(1.0 - abs(rate - 72.0) / 40.0, 0.2, 0.7)
            return round(rate, 1), confidence
        else:
            clamped = clamp(rate, self.heart_rate_range[0], self.heart_rate_range[1])
            confidence = 0.15
            return round(clamped, 1), confidence

    def get_history(self) -> VitalHistory:
        """Get vital signs history.

        Returns:
            VitalHistory object.
        """
        return self._history

    def get_trend_summary(self) -> Dict[str, Any]:
        """Get a summary of vital signs trends.

        Returns:
            Dictionary with trend information.
        """
        return {
            "respiratory_trend": self._history.get_respiratory_trend(),
            "heart_trend": self._history.get_heart_trend(),
            "avg_respiratory": self._history.get_average_respiratory(),
            "avg_heart": self._history.get_average_heart(),
            "total_readings": self._history.count,
            "last_estimate": self._last_estimate.to_dict() if self._last_estimate else None,
        }

    @property
    def last_estimate(self) -> Optional[VitalSigns]:
        """Get the last vital signs estimate."""
        return self._last_estimate

    def __repr__(self) -> str:
        return (f"VitalEstimator(enabled={self.enabled}, "
                f"readings={self._history.count})")
