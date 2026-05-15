"""
SenseWave - Event Detection & Alert Module
事件检测与告警模块 - 检测进入/离开事件、异常活动、长时间静止、
信号异常，并支持自定义告警规则引擎。
"""

import logging
import time
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Callable, Dict, List, Optional, Set, Tuple

from .utils import (
    Event,
    SignalBuffer,
    SignalSample,
    ActivityLevel,
    clamp,
    format_timestamp,
    setup_logger,
    timestamp_now,
)

logger = setup_logger("sensewave.event")


# ============================================================================
# Alert Rule
# ============================================================================

@dataclass
class AlertRule:
    """Custom alert rule definition."""
    name: str
    condition: str  # e.g., "rssi_drop", "device_missing", "high_activity"
    threshold: float = 0.0
    severity: str = "warning"
    enabled: bool = True
    cooldown: float = 60.0
    last_triggered: float = 0.0
    trigger_count: int = 0
    metadata: Dict[str, Any] = field(default_factory=dict)

    def can_trigger(self) -> bool:
        """Check if the rule can be triggered (cooldown check).

        Returns:
            True if cooldown has passed.
        """
        if not self.enabled:
            return False
        return timestamp_now() - self.last_triggered >= self.cooldown

    def trigger(self) -> None:
        """Mark the rule as triggered."""
        self.last_triggered = timestamp_now()
        self.trigger_count += 1

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "name": self.name,
            "condition": self.condition,
            "threshold": self.threshold,
            "severity": self.severity,
            "enabled": self.enabled,
            "cooldown": self.cooldown,
            "trigger_count": self.trigger_count,
            "metadata": self.metadata,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "AlertRule":
        """Create from dictionary."""
        return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})


# ============================================================================
# Event Detector
# ============================================================================

class EventDetector:
    """Detect events from WiFi signal patterns and manage alert rules."""

    def __init__(
        self,
        enabled: bool = True,
        entry_exit_threshold: float = 5.0,
        stillness_timeout: float = 1800.0,
        anomaly_time_start: str = "00:00",
        anomaly_time_end: str = "06:00",
        signal_drop_threshold: float = 15.0,
        device_missing_timeout: float = 300.0,
        alert_cooldown: float = 60.0,
    ):
        """Initialize event detector.

        Args:
            enabled: Whether event detection is enabled.
            entry_exit_threshold: RSSI change threshold for entry/exit detection (dBm).
            stillness_timeout: Seconds of stillness before alert.
            anomaly_time_start: Start of anomaly time window (HH:MM).
            anomaly_time_end: End of anomaly time window (HH:MM).
            signal_drop_threshold: RSSI drop threshold for signal anomaly (dBm).
            device_missing_timeout: Seconds before a missing device triggers alert.
            alert_cooldown: Minimum seconds between same-type alerts.
        """
        self.enabled = enabled
        self.entry_exit_threshold = entry_exit_threshold
        self.stillness_timeout = stillness_timeout
        self.anomaly_time_start = anomaly_time_start
        self.anomaly_time_end = anomaly_time_end
        self.signal_drop_threshold = signal_drop_threshold
        self.device_missing_timeout = device_missing_timeout
        self.alert_cooldown = alert_cooldown

        # State tracking
        self._previous_rssi: Dict[str, float] = {}
        self._previous_devices: Set[str] = set()
        self._last_activity_time: float = timestamp_now()
        self._last_activity_level: Optional[ActivityLevel] = None
        self._device_last_seen: Dict[str, float] = {}

        # Event history
        self._events: List[Event] = []
        self._max_events = 1000

        # Alert rules
        self._rules: Dict[str, AlertRule] = {}

        # Callbacks
        self._on_event_callbacks: List[Callable[[Event], None]] = []

        # Cooldown tracking
        self._last_alert_time: Dict[str, float] = {}

        logger.info("EventDetector initialized")

    # =========================================================================
    # Event Detection
    # =========================================================================

    def detect_events(
        self,
        buffer: SignalBuffer,
        activity_level: Optional[ActivityLevel] = None,
        presence: Optional[Dict[str, bool]] = None,
    ) -> List[Event]:
        """Run all event detection checks.

        Args:
            buffer: SignalBuffer with recent signal data.
            activity_level: Current activity level.
            presence: Presence detection results.

        Returns:
            List of detected events.
        """
        if not self.enabled:
            return []

        events: List[Event] = []

        # Detect entry/exit events
        events.extend(self._detect_entry_exit(buffer, presence))

        # Detect stillness
        events.extend(self._detect_stillness(activity_level))

        # Detect signal anomalies
        events.extend(self._detect_signal_anomalies(buffer))

        # Detect device disappearance
        events.extend(self._detect_device_missing(buffer))

        # Detect time-based anomalies
        events.extend(self._detect_time_anomaly(activity_level))

        # Check custom rules
        events.extend(self._check_custom_rules(buffer, activity_level, presence))

        # Store events
        for event in events:
            self._add_event(event)

        return events

    def _detect_entry_exit(
        self, buffer: SignalBuffer, presence: Optional[Dict[str, bool]] = None
    ) -> List[Event]:
        """Detect device entry and exit events.

        Args:
            buffer: SignalBuffer with recent signal data.
            presence: Presence detection results.

        Returns:
            List of entry/exit events.
        """
        events = []
        current_devices = set(buffer.get_all_bssids())
        now = timestamp_now()

        # New devices (entry)
        new_devices = current_devices - self._previous_devices
        for bssid in new_devices:
            sample = buffer.get_latest(bssid)
            if sample:
                event = Event(
                    event_type="device_entry",
                    description=f"Device {sample.ssid} ({bssid}) detected (RSSI: {sample.rssi:.1f} dBm)",
                    severity="info",
                    device_bssid=bssid,
                    metadata={"ssid": sample.ssid, "rssi": sample.rssi},
                )
                events.append(event)

        # Disappeared devices (exit)
        gone_devices = self._previous_devices - current_devices
        for bssid in gone_devices:
            prev_rssi = self._previous_rssi.get(bssid, -100)
            event = Event(
                event_type="device_exit",
                description=f"Device {bssid} no longer visible (last RSSI: {prev_rssi:.1f} dBm)",
                severity="info",
                device_bssid=bssid,
                metadata={"last_rssi": prev_rssi},
            )
            events.append(event)

        # RSSI changes for existing devices (presence change)
        if presence:
            for bssid, is_present in presence.items():
                was_present = self._previous_rssi.get(bssid) is not None
                if is_present and not was_present:
                    event = Event(
                        event_type="presence_detected",
                        description=f"Presence detected near {bssid}",
                        severity="info",
                        device_bssid=bssid,
                    )
                    events.append(event)

        # Update state
        self._previous_devices = current_devices
        for bssid in current_devices:
            sample = buffer.get_latest(bssid)
            if sample:
                self._previous_rssi[bssid] = sample.rssi
                self._device_last_seen[bssid] = now

        return events

    def _detect_stillness(self, activity_level: Optional[ActivityLevel]) -> List[Event]:
        """Detect prolonged stillness.

        Args:
            activity_level: Current activity level.

        Returns:
            List of stillness events.
        """
        events = []
        now = timestamp_now()

        if activity_level:
            if activity_level.level in ("light", "moderate", "vigorous"):
                self._last_activity_time = now

            stillness_duration = now - self._last_activity_time
            if stillness_duration >= self.stillness_timeout:
                if self._can_alert("stillness"):
                    event = Event(
                        event_type="stillness_alert",
                        description=f"No significant activity for {stillness_duration:.0f} seconds",
                        severity="warning",
                        metadata={"duration": stillness_duration},
                    )
                    events.append(event)
                    self._record_alert("stillness")

        self._last_activity_level = activity_level
        return events

    def _detect_signal_anomalies(self, buffer: SignalBuffer) -> List[Event]:
        """Detect sudden signal changes.

        Args:
            buffer: SignalBuffer with recent signal data.

        Returns:
            List of signal anomaly events.
        """
        events = []

        for bssid in buffer.get_all_bssids():
            sample = buffer.get_latest(bssid)
            if not sample:
                continue

            prev_rssi = self._previous_rssi.get(bssid)
            if prev_rssi is None:
                continue

            drop = prev_rssi - sample.rssi  # Positive means signal got weaker
            if drop >= self.signal_drop_threshold:
                if self._can_alert(f"signal_drop_{bssid}"):
                    event = Event(
                        event_type="signal_drop",
                        description=f"Signal drop on {sample.ssid} ({bssid}): "
                                    f"{prev_rssi:.1f} -> {sample.rssi:.1f} dBm "
                                    f"(drop: {drop:.1f} dBm)",
                        severity="warning" if drop < self.signal_drop_threshold * 2 else "error",
                        device_bssid=bssid,
                        metadata={
                            "ssid": sample.ssid,
                            "previous_rssi": prev_rssi,
                            "current_rssi": sample.rssi,
                            "drop": drop,
                        },
                    )
                    events.append(event)
                    self._record_alert(f"signal_drop_{bssid}")

        return events

    def _detect_device_missing(self, buffer: SignalBuffer) -> List[Event]:
        """Detect devices that have been missing for too long.

        Args:
            buffer: SignalBuffer with recent signal data.

        Returns:
            List of device missing events.
        """
        events = []
        now = timestamp_now()
        current_devices = set(buffer.get_all_bssids())

        for bssid, last_seen in self._device_last_seen.items():
            if bssid in current_devices:
                continue

            missing_duration = now - last_seen
            if missing_duration >= self.device_missing_timeout:
                if self._can_alert(f"device_missing_{bssid}"):
                    event = Event(
                        event_type="device_missing",
                        description=f"Device {bssid} missing for {missing_duration:.0f} seconds",
                        severity="warning",
                        device_bssid=bssid,
                        metadata={"missing_duration": missing_duration},
                    )
                    events.append(event)
                    self._record_alert(f"device_missing_{bssid}")

        return events

    def _detect_time_anomaly(self, activity_level: Optional[ActivityLevel]) -> List[Event]:
        """Detect activity during anomaly time window.

        Args:
            activity_level: Current activity level.

        Returns:
            List of time anomaly events.
        """
        events = []

        if not activity_level:
            return events

        now = datetime.now()
        current_time = now.strftime("%H:%M")

        if self.anomaly_time_start <= self.anomaly_time_end:
            in_window = self.anomaly_time_start <= current_time <= self.anomaly_time_end
        else:
            # Wraps around midnight
            in_window = current_time >= self.anomaly_time_start or current_time <= self.anomaly_time_end

        if in_window and activity_level.level in ("moderate", "vigorous"):
            if self._can_alert("time_anomaly"):
                event = Event(
                    event_type="time_anomaly",
                    description=f"Activity detected during anomaly window "
                                f"({self.anomaly_time_start}-{self.anomaly_time_end}): "
                                f"{activity_level.level} activity",
                    severity="warning",
                    metadata={
                        "activity_level": activity_level.level,
                        "activity_intensity": activity_level.intensity,
                        "current_time": current_time,
                    },
                )
                events.append(event)
                self._record_alert("time_anomaly")

        return events

    # =========================================================================
    # Custom Alert Rules
    # =========================================================================

    def add_rule(self, rule: AlertRule) -> None:
        """Add a custom alert rule.

        Args:
            rule: AlertRule to add.
        """
        self._rules[rule.name] = rule
        logger.info(f"Alert rule added: {rule.name}")

    def remove_rule(self, name: str) -> bool:
        """Remove an alert rule.

        Args:
            name: Rule name.

        Returns:
            True if removed, False if not found.
        """
        if name in self._rules:
            del self._rules[name]
            logger.info(f"Alert rule removed: {name}")
            return True
        return False

    def get_rule(self, name: str) -> Optional[AlertRule]:
        """Get an alert rule by name.

        Args:
            name: Rule name.

        Returns:
            AlertRule or None.
        """
        return self._rules.get(name)

    def list_rules(self) -> List[Dict[str, Any]]:
        """List all alert rules.

        Returns:
            List of rule dictionaries.
        """
        return [rule.to_dict() for rule in self._rules.values()]

    def enable_rule(self, name: str) -> bool:
        """Enable an alert rule.

        Args:
            name: Rule name.

        Returns:
            True if enabled, False if not found.
        """
        rule = self._rules.get(name)
        if rule:
            rule.enabled = True
            return True
        return False

    def disable_rule(self, name: str) -> bool:
        """Disable an alert rule.

        Args:
            name: Rule name.

        Returns:
            True if disabled, False if not found.
        """
        rule = self._rules.get(name)
        if rule:
            rule.enabled = False
            return True
        return False

    def _check_custom_rules(
        self,
        buffer: SignalBuffer,
        activity_level: Optional[ActivityLevel],
        presence: Optional[Dict[str, bool]],
    ) -> List[Event]:
        """Evaluate all custom alert rules.

        Args:
            buffer: SignalBuffer with signal data.
            activity_level: Current activity level.
            presence: Presence detection results.

        Returns:
            List of events from triggered rules.
        """
        events = []

        for rule in self._rules.values():
            if not rule.can_trigger():
                continue

            triggered = False
            description = ""

            if rule.condition == "rssi_drop":
                for bssid in buffer.get_all_bssids():
                    sample = buffer.get_latest(bssid)
                    prev = self._previous_rssi.get(bssid)
                    if sample and prev and (prev - sample.rssi) >= rule.threshold:
                        triggered = True
                        description = (f"RSSI drop on {bssid}: {prev:.1f} -> {sample.rssi:.1f} "
                                       f"(threshold: {rule.threshold} dBm)")
                        break

            elif rule.condition == "high_activity":
                if activity_level and activity_level.intensity >= rule.threshold:
                    triggered = True
                    description = (f"High activity detected: {activity_level.level} "
                                   f"(intensity: {activity_level.intensity:.2f}, "
                                   f"threshold: {rule.threshold:.2f})")

            elif rule.condition == "device_missing":
                for bssid, last_seen in self._device_last_seen.items():
                    if timestamp_now() - last_seen >= rule.threshold:
                        triggered = True
                        description = f"Device {bssid} missing for {rule.threshold:.0f}s"
                        break

            elif rule.condition == "low_rssi":
                for bssid in buffer.get_all_bssids():
                    sample = buffer.get_latest(bssid)
                    if sample and sample.rssi <= rule.threshold:
                        triggered = True
                        description = f"Low RSSI on {bssid}: {sample.rssi:.1f} dBm"
                        break

            elif rule.condition == "presence_change":
                if presence:
                    any_present = any(presence.values())
                    if any_present and rule.threshold > 0:
                        triggered = True
                        description = "Presence detected"
                    elif not any_present and rule.threshold <= 0:
                        triggered = True
                        description = "No presence detected"

            if triggered:
                rule.trigger()
                event = Event(
                    event_type=f"rule:{rule.name}",
                    description=f"[{rule.name}] {description}",
                    severity=rule.severity,
                    metadata={"rule_name": rule.name, "rule_condition": rule.condition},
                )
                events.append(event)

        return events

    # =========================================================================
    # Event Management
    # =========================================================================

    def _add_event(self, event: Event) -> None:
        """Add an event to history and notify callbacks.

        Args:
            event: Event to add.
        """
        self._events.append(event)
        if len(self._events) > self._max_events:
            self._events = self._events[-self._max_events:]

        logger.info(f"Event: [{event.severity}] {event.event_type}: {event.description}")

        for callback in self._on_event_callbacks:
            try:
                callback(event)
            except Exception as e:
                logger.error(f"Event callback error: {e}")

    def get_events(
        self,
        event_type: Optional[str] = None,
        severity: Optional[str] = None,
        limit: int = 50,
        since: Optional[float] = None,
    ) -> List[Event]:
        """Get events from history.

        Args:
            event_type: Filter by event type.
            severity: Filter by severity.
            limit: Maximum number of events.
            since: Only events after this timestamp.

        Returns:
            List of Event objects.
        """
        events = self._events

        if event_type:
            events = [e for e in events if e.event_type == event_type]
        if severity:
            events = [e for e in events if e.severity == severity]
        if since:
            events = [e for e in events if e.timestamp >= since]

        return events[-limit:]

    def get_recent_events(self, limit: int = 10) -> List[Event]:
        """Get most recent events.

        Args:
            limit: Maximum number of events.

        Returns:
            List of recent Event objects.
        """
        return self._events[-limit:]

    def clear_events(self) -> None:
        """Clear event history."""
        self._events.clear()

    def on_event(self, callback: Callable[[Event], None]) -> None:
        """Register a callback for new events.

        Args:
            callback: Function receiving Event objects.
        """
        self._on_event_callbacks.append(callback)

    # =========================================================================
    # Alert Cooldown
    # =========================================================================

    def _can_alert(self, alert_key: str) -> bool:
        """Check if an alert can be fired (cooldown check).

        Args:
            alert_key: Alert identifier.

        Returns:
            True if cooldown has passed.
        """
        last_time = self._last_alert_time.get(alert_key, 0.0)
        return timestamp_now() - last_time >= self.alert_cooldown

    def _record_alert(self, alert_key: str) -> None:
        """Record an alert time for cooldown.

        Args:
            alert_key: Alert identifier.
        """
        self._last_alert_time[alert_key] = timestamp_now()

    # =========================================================================
    # Properties
    # =========================================================================

    @property
    def event_count(self) -> int:
        """Total number of events in history."""
        return len(self._events)

    @property
    def rule_count(self) -> int:
        """Number of configured alert rules."""
        return len(self._rules)

    def get_statistics(self) -> Dict[str, Any]:
        """Get event detection statistics.

        Returns:
            Dictionary with statistics.
        """
        type_counts: Dict[str, int] = {}
        severity_counts: Dict[str, int] = {}
        for event in self._events:
            type_counts[event.event_type] = type_counts.get(event.event_type, 0) + 1
            severity_counts[event.severity] = severity_counts.get(event.severity, 0) + 1

        return {
            "total_events": len(self._events),
            "event_types": type_counts,
            "severity_counts": severity_counts,
            "rules_configured": len(self._rules),
            "rules_enabled": sum(1 for r in self._rules.values() if r.enabled),
        }

    def __repr__(self) -> str:
        return (f"EventDetector(events={len(self._events)}, "
                f"rules={len(self._rules)}, enabled={self.enabled})")
