"""
SenseWave - Spatial Intelligence Analyzer Module
空间智能分析模块 - 基于RSSI信号变化实现人体存在检测、活动强度估算、
多设备信号融合、空间定位和信号指纹库管理。
"""

import hashlib
import json
import logging
import math
import os
import time
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from .utils import (
    ActivityLevel,
    DeviceInfo,
    Location,
    SignalBuffer,
    SignalSample,
    calculate_percentile,
    calculate_stddev,
    calculate_variance,
    clamp,
    normalize,
    peak_detect,
    rssi_to_distance,
    setup_logger,
    timestamp_now,
)

logger = setup_logger("sensewave.analyzer")


# ============================================================================
# Environment Baseline
# ============================================================================

@dataclass
class EnvironmentBaseline:
    """Environment baseline calibration data."""
    bssid: str
    avg_rssi: float = -100.0
    stddev_rssi: float = 0.0
    min_rssi: float = -100.0
    max_rssi: float = -30.0
    sample_count: int = 0
    created_at: float = field(default_factory=time.time)
    updated_at: float = field(default_factory=time.time)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "bssid": self.bssid,
            "avg_rssi": self.avg_rssi,
            "stddev_rssi": self.stddev_rssi,
            "min_rssi": self.min_rssi,
            "max_rssi": self.max_rssi,
            "sample_count": self.sample_count,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "EnvironmentBaseline":
        """Create from dictionary."""
        return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})


# ============================================================================
# Signal Fingerprint
# ============================================================================

@dataclass
class SignalFingerprint:
    """WiFi signal fingerprint for location identification."""
    name: str
    location_x: float = 0.0
    location_y: float = 0.0
    signals: Dict[str, float] = field(default_factory=dict)  # bssid -> avg_rssi
    created_at: float = field(default_factory=time.time)
    sample_count: int = 0

    def compute_hash(self) -> str:
        """Compute a hash of the fingerprint for identification.

        Returns:
            SHA256 hash string.
        """
        data = json.dumps({
            "name": self.name,
            "signals": {k: round(v, 1) for k, v in sorted(self.signals.items())},
        }, sort_keys=True)
        return hashlib.sha256(data.encode()).hexdigest()[:16]

    def distance_to(self, other: "SignalFingerprint") -> float:
        """Calculate signal distance to another fingerprint.

        Uses Euclidean distance in signal space.

        Args:
            other: Another SignalFingerprint.

        Returns:
            Signal distance (lower = more similar).
        """
        all_bssids = set(self.signals.keys()) | set(other.signals.keys())
        if not all_bssids:
            return float("inf")

        sum_sq = 0.0
        for bssid in all_bssids:
            rssi1 = self.signals.get(bssid, -100.0)
            rssi2 = other.signals.get(bssid, -100.0)
            sum_sq += (rssi1 - rssi2) ** 2

        return math.sqrt(sum_sq)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "name": self.name,
            "location_x": self.location_x,
            "location_y": self.location_y,
            "signals": self.signals,
            "hash": self.compute_hash(),
            "created_at": self.created_at,
            "sample_count": self.sample_count,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "SignalFingerprint":
        """Create from dictionary."""
        fp = cls(
            name=data["name"],
            location_x=data.get("location_x", 0.0),
            location_y=data.get("location_y", 0.0),
            signals=data.get("signals", {}),
            created_at=data.get("created_at", time.time()),
            sample_count=data.get("sample_count", 0),
        )
        return fp


# ============================================================================
# Spatial Analyzer
# ============================================================================

class SpatialAnalyzer:
    """Spatial intelligence analyzer for WiFi-based presence detection and tracking."""

    def __init__(
        self,
        presence_threshold: float = 3.0,
        activity_window: float = 30.0,
        activity_threshold_light: float = 0.15,
        activity_threshold_moderate: float = 0.35,
        activity_threshold_vigorous: float = 0.60,
        min_samples_for_detection: int = 10,
        baseline_samples: int = 50,
        baseline_update_interval: float = 300.0,
        fingerprint_min_samples: int = 20,
        location_algorithm: str = "weighted_centroid",
    ):
        """Initialize spatial analyzer.

        Args:
            presence_threshold: RSSI deviation threshold for presence detection (dBm).
            activity_window: Time window for activity analysis (seconds).
            activity_threshold_light: Threshold for light activity classification.
            activity_threshold_moderate: Threshold for moderate activity classification.
            activity_threshold_vigorous: Threshold for vigorous activity classification.
            min_samples_for_detection: Minimum samples required for detection.
            baseline_samples: Number of samples for baseline calibration.
            baseline_update_interval: Interval for baseline auto-update (seconds).
            fingerprint_min_samples: Minimum samples for fingerprint creation.
            location_algorithm: Algorithm for location estimation.
        """
        self.presence_threshold = presence_threshold
        self.activity_window = activity_window
        self.activity_threshold_light = activity_threshold_light
        self.activity_threshold_moderate = activity_threshold_moderate
        self.activity_threshold_vigorous = activity_threshold_vigorous
        self.min_samples_for_detection = min_samples_for_detection
        self.baseline_samples = baseline_samples
        self.baseline_update_interval = baseline_update_interval
        self.fingerprint_min_samples = fingerprint_min_samples
        self.location_algorithm = location_algorithm

        # Environment baselines: bssid -> EnvironmentBaseline
        self._baselines: Dict[str, EnvironmentBaseline] = {}
        self._baseline_last_update: float = 0.0
        self._baseline_calibrated = False

        # Fingerprint database
        self._fingerprints: Dict[str, SignalFingerprint] = {}  # name -> fingerprint
        self._fingerprint_buffer: Dict[str, Dict[str, List[float]]] = {}  # name -> {bssid: [rssi]}

        # State tracking
        self._presence_state: Dict[str, bool] = {}  # bssid -> is_present
        self._last_activity: Optional[ActivityLevel] = None
        self._last_location: Optional[Location] = None

        # Calibration state
        self._calibrating = False
        self._calibration_samples: Dict[str, List[float]] = defaultdict(list)

        logger.info("SpatialAnalyzer initialized")

    # =========================================================================
    # Presence Detection
    # =========================================================================

    def detect_presence(self, buffer: SignalBuffer) -> Dict[str, bool]:
        """Detect human presence based on RSSI signal deviations from baseline.

        Args:
            buffer: SignalBuffer containing recent signal data.

        Returns:
            Dictionary mapping BSSID to presence detection result.
        """
        results = {}
        bssids = buffer.get_all_bssids()

        for bssid in bssids:
            history = buffer.get_rssi_series(bssid, duration=self.activity_window)

            if len(history) < self.min_samples_for_detection:
                results[bssid] = False
                continue

            baseline = self._baselines.get(bssid)
            if baseline is None:
                # No baseline, use simple variance-based detection
                variance = calculate_variance(history)
                # High variance suggests movement/presence
                is_present = variance > self.presence_threshold
            else:
                # Compare current readings to baseline
                current_avg = sum(history) / len(history)
                deviation = abs(current_avg - baseline.avg_rssi)
                current_stddev = calculate_stddev(history) if len(history) >= 2 else 0.0

                # Presence is detected when deviation exceeds threshold
                # or when current variability is significantly higher than baseline
                is_present = (
                    deviation > self.presence_threshold or
                    (baseline.stddev_rssi > 0 and current_stddev > baseline.stddev_rssi * 2.0)
                )

            results[bssid] = is_present
            self._presence_state[bssid] = is_present

        return results

    def is_anyone_present(self, buffer: SignalBuffer) -> bool:
        """Check if any presence is detected across all devices.

        Args:
            buffer: SignalBuffer containing recent signal data.

        Returns:
            True if presence detected on any device.
        """
        presence = self.detect_presence(buffer)
        return any(presence.values())

    def get_presence_confidence(self, buffer: SignalBuffer, bssid: str) -> float:
        """Get confidence score for presence detection.

        Args:
            buffer: SignalBuffer containing recent signal data.
            bssid: MAC address of the device.

        Returns:
            Confidence score between 0.0 and 1.0.
        """
        history = buffer.get_rssi_series(bssid, duration=self.activity_window)
        if len(history) < self.min_samples_for_detection:
            return 0.0

        baseline = self._baselines.get(bssid)
        if baseline is None:
            variance = calculate_variance(history)
            confidence = clamp(variance / (self.presence_threshold * 2.0), 0.0, 1.0)
        else:
            current_avg = sum(history) / len(history)
            deviation = abs(current_avg - baseline.avg_rssi)
            confidence = clamp(deviation / (self.presence_threshold * 2.0), 0.0, 1.0)

        return confidence

    # =========================================================================
    # Activity Analysis
    # =========================================================================

    def analyze_activity(self, buffer: SignalBuffer) -> ActivityLevel:
        """Analyze activity intensity based on signal variability.

        Args:
            buffer: SignalBuffer containing recent signal data.

        Returns:
            ActivityLevel with classification and intensity.
        """
        bssids = buffer.get_all_bssids()
        if not bssids:
            return ActivityLevel(level="unknown", intensity=0.0, confidence=0.0)

        intensities = []

        for bssid in bssids:
            history = buffer.get_rssi_series(bssid, duration=self.activity_window)
            if len(history) < self.min_samples_for_detection:
                continue

            # Calculate multiple signal features
            variance = calculate_variance(history)
            stddev = calculate_stddev(history) if len(history) >= 2 else 0.0
            range_val = max(history) - min(history)

            # Normalize features
            norm_variance = clamp(variance / 25.0, 0.0, 1.0)
            norm_stddev = clamp(stddev / 5.0, 0.0, 1.0)
            norm_range = clamp(range_val / 20.0, 0.0, 1.0)

            # Weighted combination
            intensity = 0.4 * norm_variance + 0.3 * norm_stddev + 0.3 * norm_range
            intensities.append(intensity)

        if not intensities:
            return ActivityLevel(level="unknown", intensity=0.0, confidence=0.0)

        # Average intensity across devices
        avg_intensity = sum(intensities) / len(intensities)
        activity = ActivityLevel.from_intensity(avg_intensity)
        self._last_activity = activity
        return activity

    def get_activity_history(
        self, buffer: SignalBuffer, window_seconds: float = 300.0, step_seconds: float = 30.0
    ) -> List[ActivityLevel]:
        """Get activity level history over a time window.

        Args:
            buffer: SignalBuffer containing signal data.
            window_seconds: Total time window to analyze.
            step_seconds: Time step between analysis points.

        Returns:
            List of ActivityLevel objects.
        """
        history = []
        now = time.time()
        steps = int(window_seconds / step_seconds)

        for i in range(steps):
            t = now - window_seconds + i * step_seconds
            # Create a temporary buffer view for this time window
            temp_samples = []
            for bssid in buffer.get_all_bssids():
                bssid_history = buffer.get_history(bssid, duration=window_seconds)
                relevant = [s for s in bssid_history if s.timestamp <= t + step_seconds and s.timestamp >= t]
                temp_samples.extend(relevant)

            if len(temp_samples) < self.min_samples_for_detection:
                history.append(ActivityLevel(level="unknown", intensity=0.0, confidence=0.0))
                continue

            # Calculate intensity from the samples
            rssi_values = [s.rssi for s in temp_samples]
            variance = calculate_variance(rssi_values)
            stddev = calculate_stddev(rssi_values) if len(rssi_values) >= 2 else 0.0
            range_val = max(rssi_values) - min(rssi_values)

            norm_variance = clamp(variance / 25.0, 0.0, 1.0)
            norm_stddev = clamp(stddev / 5.0, 0.0, 1.0)
            norm_range = clamp(range_val / 20.0, 0.0, 1.0)

            intensity = 0.4 * norm_variance + 0.3 * norm_stddev + 0.3 * norm_range
            activity = ActivityLevel.from_intensity(intensity)
            activity.timestamp = t + step_seconds
            history.append(activity)

        return history

    # =========================================================================
    # Multi-Device Signal Fusion
    # =========================================================================

    def fuse_signals(self, buffer: SignalBuffer) -> Dict[str, float]:
        """Fuse signals from multiple devices into a unified presence metric.

        Args:
            buffer: SignalBuffer containing signal data.

        Returns:
            Dictionary with fusion results: 'presence_score', 'stability', 'entropy'.
        """
        bssids = buffer.get_all_bssids()
        if not bssids:
            return {"presence_score": 0.0, "stability": 0.0, "entropy": 0.0}

        presence_scores = []
        stability_scores = []
        all_rssi = []

        for bssid in bssids:
            history = buffer.get_rssi_series(bssid, duration=self.activity_window)
            if len(history) < 3:
                continue

            all_rssi.extend(history)

            # Presence score based on deviation from baseline
            baseline = self._baselines.get(bssid)
            current_avg = sum(history) / len(history)
            if baseline:
                deviation = abs(current_avg - baseline.avg_rssi)
                score = clamp(deviation / (self.presence_threshold * 2.0), 0.0, 1.0)
            else:
                score = 0.5  # Unknown baseline, neutral score
            presence_scores.append(score)

            # Stability score (inverse of variability)
            stddev = calculate_stddev(history) if len(history) >= 2 else 0.0
            stability = clamp(1.0 - stddev / 10.0, 0.0, 1.0)
            stability_scores.append(stability)

        if not presence_scores:
            return {"presence_score": 0.0, "stability": 0.0, "entropy": 0.0}

        # Calculate signal entropy
        entropy = self._calculate_entropy(all_rssi) if all_rssi else 0.0

        return {
            "presence_score": sum(presence_scores) / len(presence_scores),
            "stability": sum(stability_scores) / len(stability_scores),
            "entropy": entropy,
        }

    @staticmethod
    def _calculate_entropy(values: List[float], bins: int = 10) -> float:
        """Calculate Shannon entropy of signal values.

        Args:
            values: List of signal values.
            bins: Number of histogram bins.

        Returns:
            Entropy value.
        """
        if not values:
            return 0.0

        min_val = min(values)
        max_val = max(values)
        if max_val == min_val:
            return 0.0

        bin_width = (max_val - min_val) / bins
        if bin_width == 0:
            return 0.0

        counts = [0] * bins
        for v in values:
            idx = min(int((v - min_val) / bin_width), bins - 1)
            counts[idx] += 1

        total = len(values)
        entropy = 0.0
        for count in counts:
            if count > 0:
                p = count / total
                entropy -= p * math.log2(p)

        return entropy

    # =========================================================================
    # Location Estimation
    # =========================================================================

    def estimate_location(self, buffer: SignalBuffer) -> Location:
        """Estimate location based on signal strengths using weighted centroid.

        Args:
            buffer: SignalBuffer containing signal data.

        Returns:
            Estimated Location.
        """
        bssids = buffer.get_all_bssids()

        if not bssids or not self._fingerprints:
            return Location(confidence=0.0)

        # Get current signal readings
        current_signals: Dict[str, float] = {}
        for bssid in bssids:
            latest = buffer.get_latest(bssid)
            if latest:
                current_signals[bssid] = latest.rssi

        if not current_signals:
            return Location(confidence=0.0)

        if self.location_algorithm == "weighted_centroid":
            return self._weighted_centroid(current_signals)
        elif self.location_algorithm == "nearest_fingerprint":
            return self._nearest_fingerprint(current_signals)
        else:
            return self._weighted_centroid(current_signals)

    def _weighted_centroid(self, current_signals: Dict[str, float]) -> Location:
        """Estimate location using weighted centroid of known AP positions.

        Args:
            current_signals: Current signal readings.

        Returns:
            Estimated Location.
        """
        total_weight = 0.0
        x_sum = 0.0
        y_sum = 0.0

        for bssid, rssi in current_signals.items():
            # Use inverse distance as weight
            distance = rssi_to_distance(rssi)
            weight = 1.0 / max(distance, 0.1)
            total_weight += weight

            # Assume APs are at fixed positions (use fingerprint data if available)
            # Default: distribute APs in a circle
            idx = hash(bssid) % 8
            angle = (idx / 8.0) * 2 * math.pi
            ap_distance = 5.0  # Assume APs are 5 meters away
            x_sum += weight * ap_distance * math.cos(angle)
            y_sum += weight * ap_distance * math.sin(angle)

        if total_weight == 0:
            return Location(confidence=0.0)

        x = x_sum / total_weight
        y = y_sum / total_weight

        # Confidence based on number of visible APs
        confidence = clamp(len(current_signals) / 4.0, 0.0, 1.0)

        location = Location(x=x, y=y, confidence=confidence)
        self._last_location = location
        return location

    def _nearest_fingerprint(self, current_signals: Dict[str, float]) -> Location:
        """Estimate location by matching to nearest fingerprint.

        Args:
            current_signals: Current signal readings.

        Returns:
            Estimated Location.
        """
        if not self._fingerprints:
            return Location(confidence=0.0)

        # Create a temporary fingerprint from current signals
        current_fp = SignalFingerprint(name="current", signals=current_signals)

        # Find nearest fingerprint
        best_match = None
        best_distance = float("inf")

        for fp in self._fingerprints.values():
            dist = current_fp.distance_to(fp)
            if dist < best_distance:
                best_distance = dist
                best_match = fp

        if best_match is None:
            return Location(confidence=0.0)

        # Confidence inversely proportional to distance
        confidence = clamp(1.0 - best_distance / 50.0, 0.0, 1.0)

        location = Location(
            x=best_match.location_x,
            y=best_match.location_y,
            confidence=confidence,
        )
        self._last_location = location
        return location

    # =========================================================================
    # Signal Fingerprint Management
    # =========================================================================

    def start_fingerprint_recording(self, name: str) -> None:
        """Start recording signal samples for a fingerprint.

        Args:
            name: Name for the fingerprint location.
        """
        self._fingerprint_buffer[name] = defaultdict(list)
        logger.info(f"Started fingerprint recording: {name}")

    def add_fingerprint_sample(self, name: str, bssid: str, rssi: float) -> None:
        """Add a signal sample for fingerprint recording.

        Args:
            name: Fingerprint name.
            bssid: MAC address.
            rssi: Signal strength.
        """
        if name not in self._fingerprint_buffer:
            self._fingerprint_buffer[name] = defaultdict(list)
        self._fingerprint_buffer[name][bssid].append(rssi)

    def add_fingerprint_samples(self, name: str, samples: List[SignalSample]) -> None:
        """Add multiple signal samples for fingerprint recording.

        Args:
            name: Fingerprint name.
            samples: List of SignalSample objects.
        """
        for sample in samples:
            self.add_fingerprint_sample(name, sample.bssid, sample.rssi)

    def save_fingerprint(self, name: str, location_x: float = 0.0, location_y: float = 0.0) -> Optional[SignalFingerprint]:
        """Save recorded samples as a fingerprint.

        Args:
            name: Fingerprint name.
            location_x: X coordinate of the location.
            location_y: Y coordinate of the location.

        Returns:
            Created SignalFingerprint or None if insufficient samples.
        """
        if name not in self._fingerprint_buffer:
            logger.warning(f"No recording data for fingerprint: {name}")
            return None

        signals = {}
        total_samples = 0

        for bssid, rssi_list in self._fingerprint_buffer[name].items():
            if len(rssi_list) < 3:
                continue
            avg_rssi = round(sum(rssi_list) / len(rssi_list), 1)
            signals[bssid] = avg_rssi
            total_samples += len(rssi_list)

        if len(signals) < 1:
            logger.warning(f"Insufficient signal data for fingerprint: {name}")
            return None

        fp = SignalFingerprint(
            name=name,
            location_x=location_x,
            location_y=location_y,
            signals=signals,
            sample_count=total_samples,
        )

        self._fingerprints[name] = fp
        del self._fingerprint_buffer[name]
        logger.info(f"Fingerprint saved: {name} ({len(signals)} APs, {total_samples} samples)")
        return fp

    def match_fingerprint(self, samples: List[SignalSample]) -> Optional[Tuple[str, float]]:
        """Match current signals against the fingerprint database.

        Args:
            samples: Current signal samples.

        Returns:
            Tuple of (fingerprint_name, distance) or None.
        """
        if not self._fingerprints or not samples:
            return None

        current_signals = {s.bssid: s.rssi for s in samples}
        current_fp = SignalFingerprint(name="current", signals=current_signals)

        best_match = None
        best_distance = float("inf")

        for fp in self._fingerprints.values():
            dist = current_fp.distance_to(fp)
            if dist < best_distance:
                best_distance = dist
                best_match = fp

        if best_match:
            return (best_match.name, best_distance)
        return None

    def delete_fingerprint(self, name: str) -> bool:
        """Delete a fingerprint from the database.

        Args:
            name: Fingerprint name.

        Returns:
            True if deleted, False if not found.
        """
        if name in self._fingerprints:
            del self._fingerprints[name]
            logger.info(f"Fingerprint deleted: {name}")
            return True
        return False

    def list_fingerprints(self) -> List[Dict[str, Any]]:
        """List all saved fingerprints.

        Returns:
            List of fingerprint info dictionaries.
        """
        return [fp.to_dict() for fp in self._fingerprints.values()]

    def load_fingerprints(self, filepath: str) -> bool:
        """Load fingerprints from a JSON file.

        Args:
            filepath: Path to the JSON file.

        Returns:
            True if loaded successfully.
        """
        try:
            with open(filepath, "r", encoding="utf-8") as f:
                data = json.load(f)
            for fp_data in data.get("fingerprints", []):
                fp = SignalFingerprint.from_dict(fp_data)
                self._fingerprints[fp.name] = fp
            logger.info(f"Loaded {len(data.get('fingerprints', []))} fingerprints from {filepath}")
            return True
        except (IOError, json.JSONDecodeError) as e:
            logger.error(f"Failed to load fingerprints: {e}")
            return False

    def save_fingerprints(self, filepath: str) -> bool:
        """Save fingerprints to a JSON file.

        Args:
            filepath: Path to the JSON file.

        Returns:
            True if saved successfully.
        """
        try:
            os.makedirs(os.path.dirname(filepath) if os.path.dirname(filepath) else ".", exist_ok=True)
            data = {
                "fingerprints": [fp.to_dict() for fp in self._fingerprints.values()],
                "saved_at": time.time(),
            }
            with open(filepath, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
            logger.info(f"Saved {len(self._fingerprints)} fingerprints to {filepath}")
            return True
        except (IOError, OSError) as e:
            logger.error(f"Failed to save fingerprints: {e}")
            return False

    # =========================================================================
    # Environment Baseline Calibration
    # =========================================================================

    def start_calibration(self) -> None:
        """Start environment baseline calibration."""
        self._calibrating = True
        self._calibration_samples.clear()
        logger.info("Baseline calibration started - ensure the room is empty")

    def add_calibration_sample(self, bssid: str, rssi: float) -> None:
        """Add a sample for baseline calibration.

        Args:
            bssid: MAC address.
            rssi: Signal strength.
        """
        if not self._calibrating:
            return
        self._calibration_samples[bssid].append(rssi)

    def add_calibration_samples(self, samples: List[SignalSample]) -> None:
        """Add multiple samples for calibration.

        Args:
            samples: List of SignalSample objects.
        """
        for sample in samples:
            self.add_calibration_sample(sample.bssid, sample.rssi)

    def finish_calibration(self) -> Dict[str, EnvironmentBaseline]:
        """Finish calibration and compute baselines.

        Returns:
            Dictionary of computed baselines.
        """
        self._calibrating = False
        self._baselines.clear()

        for bssid, rssi_list in self._calibration_samples.items():
            if len(rssi_list) < 5:
                logger.warning(f"Insufficient calibration samples for {bssid}: {len(rssi_list)}")
                continue

            import statistics
            baseline = EnvironmentBaseline(
                bssid=bssid,
                avg_rssi=round(statistics.mean(rssi_list), 2),
                stddev_rssi=round(statistics.stdev(rssi_list), 2) if len(rssi_list) >= 2 else 0.0,
                min_rssi=min(rssi_list),
                max_rssi=max(rssi_list),
                sample_count=len(rssi_list),
            )
            self._baselines[bssid] = baseline

        self._baseline_calibrated = len(self._baselines) > 0
        self._baseline_last_update = time.time()
        self._calibration_samples.clear()

        logger.info(f"Baseline calibration complete: {len(self._baselines)} devices calibrated")
        return self._baselines

    def auto_update_baseline(self, buffer: SignalBuffer) -> bool:
        """Automatically update baseline if enough time has passed and conditions are met.

        Args:
            buffer: SignalBuffer containing signal data.

        Returns:
            True if baseline was updated.
        """
        now = time.time()
        if now - self._baseline_last_update < self.baseline_update_interval:
            return False

        # Only update if no presence is detected (room is empty)
        if self.is_anyone_present(buffer):
            return False

        # Collect samples for each BSSID
        for bssid in buffer.get_all_bssids():
            history = buffer.get_rssi_series(bssid, duration=self.baseline_update_interval)
            if len(history) < self.baseline_samples:
                continue

            import statistics
            baseline = self._baselines.get(bssid)
            new_avg = round(statistics.mean(history), 2)
            new_stddev = round(statistics.stdev(history), 2) if len(history) >= 2 else 0.0

            if baseline:
                # Smooth update
                baseline.avg_rssi = round(0.7 * baseline.avg_rssi + 0.3 * new_avg, 2)
                baseline.stddev_rssi = round(0.7 * baseline.stddev_rssi + 0.3 * new_stddev, 2)
                baseline.min_rssi = min(baseline.min_rssi, min(history))
                baseline.max_rssi = max(baseline.max_rssi, max(history))
                baseline.sample_count += len(history)
                baseline.updated_at = now
            else:
                self._baselines[bssid] = EnvironmentBaseline(
                    bssid=bssid,
                    avg_rssi=new_avg,
                    stddev_rssi=new_stddev,
                    min_rssi=min(history),
                    max_rssi=max(history),
                    sample_count=len(history),
                )

        self._baseline_last_update = now
        self._baseline_calibrated = len(self._baselines) > 0
        return True

    def get_baselines(self) -> Dict[str, EnvironmentBaseline]:
        """Get all environment baselines.

        Returns:
            Dictionary of baselines.
        """
        return dict(self._baselines)

    @property
    def is_calibrated(self) -> bool:
        """Check if baseline calibration has been performed."""
        return self._baseline_calibrated

    @property
    def is_calibrating(self) -> bool:
        """Check if calibration is in progress."""
        return self._calibrating

    @property
    def last_activity(self) -> Optional[ActivityLevel]:
        """Get the last computed activity level."""
        return self._last_activity

    @property
    def last_location(self) -> Optional[Location]:
        """Get the last estimated location."""
        return self._last_location

    def __repr__(self) -> str:
        return (f"SpatialAnalyzer(baselines={len(self._baselines)}, "
                f"fingerprints={len(self._fingerprints)}, "
                f"calibrated={self._baseline_calibrated})")
