"""
SenseWave - WiFi Signal Scanner Module
WiFi信号采集模块 - 支持Linux/macOS/Windows跨平台WiFi信号扫描，
包含信号平滑处理和模拟数据模式。
"""

import logging
import math
import os
import random
import re
import subprocess
import sys
import threading
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Tuple

from .utils import (
    DeviceInfo,
    ExponentialSmoothing,
    MovingAverage,
    SignalBuffer,
    SignalSample,
    command_exists,
    get_platform,
    is_linux,
    is_macos,
    is_windows,
    rssi_to_quality,
    run_command,
    setup_logger,
)

logger = setup_logger("sensewave.scanner")


# ============================================================================
# Platform-Specific Parsers
# ============================================================================

class LinuxParser:
    """Parse WiFi scan output from Linux iwlist/iw commands."""

    @staticmethod
    def parse_iwlist(output: str) -> List[Dict[str, Any]]:
        """Parse output from iwlist scan.

        Args:
            output: Raw iwlist command output.

        Returns:
            List of parsed AP dictionaries.
        """
        results = []
        current_ap: Dict[str, Any] = {}
        lines = output.split("\n")

        for line in lines:
            line = line.strip()

            # New cell
            cell_match = re.match(r"Cell \d+ - (?:Address|Address:)\s*([0-9A-Fa-f:]{17})", line)
            if cell_match:
                if current_ap:
                    results.append(current_ap)
                current_ap = {"bssid": cell_match.group(1).upper()}
                continue

            # ESSID
            essid_match = re.match(r"ESSID:\"?([^\"]+)\"?", line)
            if essid_match and current_ap:
                current_ap["ssid"] = essid_match.group(1)
                continue

            # Frequency/Channel
            freq_match = re.match(r"Frequency:(\d+\.?\d*)\s*GHz\s*\(Channel\s*(\d+)\)", line)
            if freq_match and current_ap:
                current_ap["frequency"] = float(freq_match.group(1)) * 1000  # MHz
                current_ap["channel"] = int(freq_match.group(2))
                continue

            # Quality/Signal level
            quality_match = re.match(
                r"Quality[=:]\s*(\d+)/(\d+).*Signal level[=:]\s*(-?\d+)\s*dBm", line
            )
            if quality_match and current_ap:
                current_ap["signal_quality"] = int(quality_match.group(1))
                current_ap["rssi"] = int(quality_match.group(3))
                continue

            # Alternative signal format
            signal_match = re.match(r"Signal level[=:]\s*(-?\d+)\s*dBm", line)
            if signal_match and current_ap and "rssi" not in current_ap:
                current_ap["rssi"] = int(signal_match.group(1))
                continue

        if current_ap:
            results.append(current_ap)

        return results

    @staticmethod
    def parse_iw_dev(output: str) -> List[Dict[str, Any]]:
        """Parse output from iw dev scan.

        Args:
            output: Raw iw dev command output.

        Returns:
            List of parsed AP dictionaries.
        """
        results = []
        current_ap: Dict[str, Any] = {}
        lines = output.split("\n")

        for line in lines:
            line = line.strip()

            # BSSID
            bssid_match = re.match(r"BSS\s+([0-9A-Fa-f:]{17})", line)
            if bssid_match:
                if current_ap:
                    results.append(current_ap)
                current_ap = {"bssid": bssid_match.group(1).upper()}
                continue

            # SSID
            ssid_match = re.match(r"SSID:\s*(.+)", line)
            if ssid_match and current_ap:
                current_ap["ssid"] = ssid_match.group(1).strip()
                continue

            # Signal
            signal_match = re.match(r"signal:\s*(-?\d+(?:\.\d+)?)\s*dBm", line)
            if signal_match and current_ap:
                current_ap["rssi"] = int(float(signal_match.group(1)))
                continue

            # Frequency
            freq_match = re.match(r"freq:\s*(\d+)", line)
            if freq_match and current_ap:
                current_ap["frequency"] = int(freq_match.group(1))
                continue

            # Channel
            chan_match = re.match(r"channel:\s*(\d+)", line)
            if chan_match and current_ap:
                current_ap["channel"] = int(chan_match.group(1))
                continue

        if current_ap:
            results.append(current_ap)

        return results


class MacOSParser:
    """Parse WiFi scan output from macOS airport command."""

    @staticmethod
    def parse_airport(output: str) -> List[Dict[str, Any]]:
        """Parse output from /System/Library/PrivateFrameworks/Apple80211.framework/.../airport.

        Args:
            output: Raw airport command output.

        Returns:
            List of parsed AP dictionaries.
        """
        results = []
        lines = output.strip().split("\n")

        if not lines:
            return results

        # Find header line
        header_idx = -1
        for i, line in enumerate(lines):
            if "SSID" in line.upper() and "BSSID" in line.upper():
                header_idx = i
                break

        if header_idx < 0:
            return results

        # Parse data lines
        for line in lines[header_idx + 1:]:
            parts = line.split()
            if len(parts) < 6:
                continue

            try:
                bssid = parts[0].upper()
                rssi = int(parts[1])
                channel = int(parts[2])

                # Parse frequency from channel (2.4GHz: ch 1-14, 5GHz: ch 36-165)
                if channel <= 14:
                    frequency = 2412 + (channel - 1) * 5
                else:
                    frequency = 5000 + channel * 5

                ssid = " ".join(parts[6:]) if len(parts) > 6 else ""

                results.append({
                    "bssid": bssid,
                    "ssid": ssid,
                    "rssi": rssi,
                    "channel": channel,
                    "frequency": float(frequency),
                })
            except (ValueError, IndexError):
                continue

        return results


class WindowsParser:
    """Parse WiFi scan output from Windows netsh wlan command."""

    @staticmethod
    def parse_netsh(output: str) -> List[Dict[str, Any]]:
        """Parse output from netsh wlan show networks mode=bssid.

        Args:
            output: Raw netsh command output.

        Returns:
            List of parsed AP dictionaries.
        """
        results = []
        current_ap: Dict[str, Any] = {}
        lines = output.split("\n")

        for line in lines:
            line = line.strip()

            # SSID
            ssid_match = re.match(r"SSID\s*\d+\s*:\s*(.+)", line)
            if ssid_match:
                if current_ap:
                    results.append(current_ap)
                current_ap = {"ssid": ssid_match.group(1).strip()}
                continue

            # BSSID
            bssid_match = re.match(r"BSSID\s*\d+\s*:\s*([0-9A-Fa-f:]{17})", line)
            if bssid_match and current_ap:
                current_ap["bssid"] = bssid_match.group(1).upper()
                continue

            # Signal
            signal_match = re.match(r"Signal\s*:\s*(\d+)%", line)
            if signal_match and current_ap:
                quality = int(signal_match.group(1))
                current_ap["signal_quality"] = quality
                # Convert percentage to approximate RSSI
                current_ap["rssi"] = int(-100 + (quality / 100.0) * 70)
                continue

            # Channel
            channel_match = re.match(r"Channel\s*:\s*(\d+)", line)
            if channel_match and current_ap:
                current_ap["channel"] = int(channel_match.group(1))
                continue

            # Radio type (for frequency)
            radio_match = re.match(r"Radio type\s*:\s*(.+)", line)
            if radio_match and current_ap:
                radio = radio_match.group(1).strip().lower()
                channel = current_ap.get("channel", 1)
                if "5" in radio:
                    current_ap["frequency"] = 5000.0 + channel * 5.0
                else:
                    current_ap["frequency"] = 2412.0 + (channel - 1) * 5.0
                continue

        if current_ap:
            results.append(current_ap)

        return results


# ============================================================================
# Simulated Scanner
# ============================================================================

class SimulatedScanner:
    """Generate simulated WiFi signal data for testing and demonstration."""

    # Common SSID prefixes for realistic simulation
    SSID_PREFIXES = [
        "HomeWiFi", "OfficeNet", "Guest_5G", "IoT-Network",
        "TP-LINK_", "ASUS_", "Netgear_", "Huawei_",
        "ChinaNet-", "ChinaUnicom", "CMCC-", "Xiaomi_",
    ]

    def __init__(self, num_devices: int = 5, seed: Optional[int] = None):
        """Initialize simulated scanner.

        Args:
            num_devices: Number of simulated devices.
            seed: Random seed for reproducibility.
        """
        self.num_devices = num_devices
        self._rng = random.Random(seed)
        self._devices: List[Dict[str, Any]] = []
        self._init_devices()

    def _init_devices(self) -> None:
        """Initialize simulated device parameters."""
        self._devices = []
        for i in range(self.num_devices):
            bssid = ":".join(
                f"{self._rng.randint(0, 255):02X}" for _ in range(6)
            )
            ssid_prefix = self._rng.choice(self.SSID_PREFIXES)
            ssid = f"{ssid_prefix}{self._rng.randint(100, 999)}"
            base_rssi = self._rng.uniform(-75, -35)
            channel = self._rng.choice([1, 6, 11, 36, 40, 44, 48, 149, 153, 157])
            frequency = 2412.0 + (channel - 1) * 5.0 if channel <= 14 else 5000.0 + channel * 5.0

            self._devices.append({
                "bssid": bssid,
                "ssid": ssid,
                "base_rssi": base_rssi,
                "rssi_variation": self._rng.uniform(1.0, 5.0),
                "channel": channel,
                "frequency": frequency,
                "drift_speed": self._rng.uniform(0.01, 0.05),
                "phase": self._rng.uniform(0, 2 * math.pi),
            })

    def scan(self) -> List[Dict[str, Any]]:
        """Generate a simulated scan result.

        Returns:
            List of simulated AP dictionaries.
        """
        now = time.time()
        results = []

        for device in self._devices:
            # Simulate RSSI with slow drift and random noise
            drift = math.sin(now * device["drift_speed"] + device["phase"]) * device["rssi_variation"]
            noise = self._rng.gauss(0, device["rssi_variation"] * 0.3)
            rssi = round(device["base_rssi"] + drift + noise, 1)

            results.append({
                "bssid": device["bssid"],
                "ssid": device["ssid"],
                "rssi": int(rssi),
                "channel": device["channel"],
                "frequency": device["frequency"],
                "signal_quality": rssi_to_quality(int(rssi)),
            })

        return results


# ============================================================================
# WiFi Scanner
# ============================================================================

class WiFiScanner:
    """Main WiFi signal scanner with cross-platform support and signal smoothing."""

    def __init__(
        self,
        scan_interval: float = 2.0,
        scan_timeout: float = 10.0,
        smoothing_window: int = 5,
        smoothing_alpha: float = 0.3,
        interface: Optional[str] = None,
        simulated_mode: bool = False,
        simulated_devices: int = 5,
        min_rssi: int = -90,
        max_rssi: int = -20,
    ):
        """Initialize WiFi scanner.

        Args:
            scan_interval: Interval between scans in seconds.
            scan_timeout: Scan command timeout in seconds.
            smoothing_window: Moving average window size.
            smoothing_alpha: Exponential smoothing factor.
            interface: Network interface name (platform-specific).
            simulated_mode: Use simulated data instead of real scanning.
            simulated_devices: Number of devices in simulated mode.
            min_rssi: Minimum RSSI filter value.
            max_rssi: Maximum RSSI filter value.
        """
        self.scan_interval = scan_interval
        self.scan_timeout = scan_timeout
        self.min_rssi = min_rssi
        self.max_rssi = max_rssi
        self.interface = interface
        self.simulated_mode = simulated_mode

        self._platform = get_platform()
        self._scan_method: Optional[str] = None
        self._simulated_scanner = SimulatedScanner(simulated_devices) if simulated_mode else None

        # Signal smoothing
        self._ma_filters: Dict[str, MovingAverage] = {}
        self._es_filters: Dict[str, ExponentialSmoothing] = {}
        self._smoothing_window = smoothing_window
        self._smoothing_alpha = smoothing_alpha

        # Signal buffer
        self.buffer = SignalBuffer(max_size=5000, max_duration=7200.0)

        # Device tracking
        self._devices: Dict[str, DeviceInfo] = {}
        self._lock = threading.Lock()

        # Scanning state
        self._scanning = False
        self._scan_thread: Optional[threading.Thread] = None
        self._stop_event = threading.Event()

        # Callbacks
        self._on_scan_callbacks: List[Callable[[List[SignalSample]], None]] = []

        # Detect scan method
        if not simulated_mode:
            self._detect_scan_method()

        logger.info(f"WiFiScanner initialized (platform={self._platform}, "
                     f"method={self._scan_method}, simulated={simulated_mode})")

    def _detect_scan_method(self) -> None:
        """Detect the best available scan method for the current platform."""
        if is_linux():
            if command_exists("iw"):
                self._scan_method = "iw"
            elif command_exists("iwlist"):
                self._scan_method = "iwlist"
            else:
                logger.warning("No WiFi scanning tool found on Linux, falling back to simulated mode")
                self.simulated_mode = True
                self._simulated_scanner = SimulatedScanner(5)
                self._scan_method = "simulated"
        elif is_macos():
            airport_path = "/System/Library/PrivateFrameworks/Apple80211.framework/Versions/Current/Resources/airport"
            if os.path.exists(airport_path):
                self._scan_method = "airport"
            else:
                logger.warning("airport command not found, falling back to simulated mode")
                self.simulated_mode = True
                self._simulated_scanner = SimulatedScanner(5)
                self._scan_method = "simulated"
        elif is_windows():
            self._scan_method = "netsh"
        else:
            logger.warning("Unknown platform, falling back to simulated mode")
            self.simulated_mode = True
            self._simulated_scanner = SimulatedScanner(5)
            self._scan_method = "simulated"

    def scan_once(self) -> List[SignalSample]:
        """Perform a single WiFi scan.

        Returns:
            List of SignalSample objects from the scan.
        """
        raw_results = self._execute_scan()
        samples = self._parse_results(raw_results)
        self._process_samples(samples)
        return samples

    def _execute_scan(self) -> List[Dict[str, Any]]:
        """Execute the platform-specific scan command.

        Returns:
            List of raw AP dictionaries.
        """
        if self.simulated_mode and self._simulated_scanner:
            return self._simulated_scanner.scan()

        try:
            if self._scan_method == "iw":
                return self._scan_iw()
            elif self._scan_method == "iwlist":
                return self._scan_iwlist()
            elif self._scan_method == "airport":
                return self._scan_airport()
            elif self._scan_method == "netsh":
                return self._scan_netsh()
            else:
                logger.warning(f"Unknown scan method: {self._scan_method}")
                return []
        except Exception as e:
            logger.error(f"Scan failed: {e}")
            return []

    def _scan_iw(self) -> List[Dict[str, Any]]:
        """Scan using iw command (Linux).

        Returns:
            List of parsed AP dictionaries.
        """
        iface = self.interface or self._detect_interface_linux()
        if not iface:
            logger.warning("No wireless interface found")
            return []

        cmd = ["iw", "dev", iface, "scan"]
        code, stdout, stderr = run_command(cmd, timeout=self.scan_timeout)
        if code != 0:
            logger.warning(f"iw scan failed: {stderr}")
            return []

        return LinuxParser.parse_iw_dev(stdout)

    def _scan_iwlist(self) -> List[Dict[str, Any]]:
        """Scan using iwlist command (Linux).

        Returns:
            List of parsed AP dictionaries.
        """
        iface = self.interface or self._detect_interface_linux()
        if not iface:
            logger.warning("No wireless interface found")
            return []

        cmd = ["iwlist", iface, "scan"]
        code, stdout, stderr = run_command(cmd, timeout=self.scan_timeout)
        if code != 0:
            logger.warning(f"iwlist scan failed: {stderr}")
            return []

        return LinuxParser.parse_iwlist(stdout)

    def _scan_airport(self) -> List[Dict[str, Any]]:
        """Scan using macOS airport command.

        Returns:
            List of parsed AP dictionaries.
        """
        airport_path = "/System/Library/PrivateFrameworks/Apple80211.framework/Versions/Current/Resources/airport"
        cmd = [airport_path, "-s"]
        code, stdout, stderr = run_command(cmd, timeout=self.scan_timeout)
        if code != 0:
            logger.warning(f"airport scan failed: {stderr}")
            return []

        return MacOSParser.parse_airport(stdout)

    def _scan_netsh(self) -> List[Dict[str, Any]]:
        """Scan using Windows netsh command.

        Returns:
            List of parsed AP dictionaries.
        """
        cmd = ["netsh", "wlan", "show", "networks", "mode=bssid"]
        code, stdout, stderr = run_command(cmd, timeout=self.scan_timeout)
        if code != 0:
            logger.warning(f"netsh scan failed: {stderr}")
            return []

        return WindowsParser.parse_netsh(stdout)

    @staticmethod
    def _detect_interface_linux() -> Optional[str]:
        """Detect wireless interface on Linux.

        Returns:
            Interface name or None.
        """
        try:
            # Check /proc/net/wireless
            with open("/proc/net/wireless", "r") as f:
                for line in f:
                    parts = line.strip().split()
                    if len(parts) >= 3 and parts[0] != "Inter-":
                        return parts[0].rstrip(":")
        except (IOError, OSError):
            pass

        # Try ip link show
        code, stdout, _ = run_command(["ip", "link", "show"], timeout=5.0)
        if code == 0:
            for line in stdout.split("\n"):
                if "wl" in line.lower():
                    match = re.search(r"\d+:\s*(\w+):", line)
                    if match:
                        return match.group(1)

        return None

    def _parse_results(self, raw_results: List[Dict[str, Any]]) -> List[SignalSample]:
        """Parse raw scan results into SignalSample objects.

        Args:
            raw_results: List of raw AP dictionaries.

        Returns:
            List of SignalSample objects.
        """
        samples = []
        now = time.time()

        for ap in raw_results:
            bssid = ap.get("bssid", "")
            if not bssid:
                continue

            rssi = ap.get("rssi", -100)
            if not (self.min_rssi <= rssi <= self.max_rssi):
                continue

            sample = SignalSample(
                bssid=bssid,
                ssid=ap.get("ssid", ""),
                rssi=float(rssi),
                frequency=ap.get("frequency"),
                channel=ap.get("channel"),
                timestamp=now,
            )
            samples.append(sample)

        return samples

    def _process_samples(self, samples: List[SignalSample]) -> None:
        """Process scanned samples: smooth, buffer, update devices.

        Args:
            samples: List of SignalSample objects.
        """
        with self._lock:
            for sample in samples:
                bssid = sample.bssid

                # Initialize filters if needed
                if bssid not in self._ma_filters:
                    self._ma_filters[bssid] = MovingAverage(self._smoothing_window)
                    self._es_filters[bssid] = ExponentialSmoothing(self._smoothing_alpha)

                # Apply smoothing
                ma_value = self._ma_filters[bssid].update(sample.rssi)
                es_value = self._es_filters[bssid].update(sample.rssi)

                # Update sample with smoothed RSSI
                sample.rssi = es_value

                # Buffer the sample
                self.buffer.add(sample)

                # Update device info
                if bssid not in self._devices:
                    self._devices[bssid] = DeviceInfo(
                        bssid=bssid,
                        ssid=sample.ssid,
                        rssi=sample.rssi,
                        frequency=sample.frequency,
                        channel=sample.channel,
                        first_seen=sample.timestamp,
                        last_seen=sample.timestamp,
                        sample_count=1,
                    )
                else:
                    device = self._devices[bssid]
                    device.update(sample.rssi)
                    if sample.ssid:
                        device.ssid = sample.ssid
                    if sample.frequency:
                        device.frequency = sample.frequency
                    if sample.channel:
                        device.channel = sample.channel

                    # Update statistics
                    history = self.buffer.get_rssi_series(bssid, duration=300.0)
                    if len(history) >= 2:
                        import statistics
                        device.avg_rssi = statistics.mean(history)
                        device.rssi_stddev = statistics.stdev(history) if len(history) >= 2 else 0.0

        # Notify callbacks
        for callback in self._on_scan_callbacks:
            try:
                callback(samples)
            except Exception as e:
                logger.error(f"Scan callback error: {e}")

    def start_continuous(self) -> None:
        """Start continuous scanning in a background thread."""
        if self._scanning:
            logger.warning("Scanner is already running")
            return

        self._scanning = True
        self._stop_event.clear()
        self._scan_thread = threading.Thread(target=self._continuous_scan_loop, daemon=True)
        self._scan_thread.start()
        logger.info("Continuous scanning started")

    def stop_continuous(self) -> None:
        """Stop continuous scanning."""
        if not self._scanning:
            return

        self._scanning = False
        self._stop_event.set()
        if self._scan_thread and self._scan_thread.is_alive():
            self._scan_thread.join(timeout=self.scan_interval * 2)
        logger.info("Continuous scanning stopped")

    def _continuous_scan_loop(self) -> None:
        """Background thread loop for continuous scanning."""
        while not self._stop_event.is_set():
            try:
                self.scan_once()
            except Exception as e:
                logger.error(f"Continuous scan error: {e}")
            self._stop_event.wait(self.scan_interval)

    def on_scan(self, callback: Callable[[List[SignalSample]], None]) -> None:
        """Register a callback to be called after each scan.

        Args:
            callback: Function receiving list of SignalSample objects.
        """
        self._on_scan_callbacks.append(callback)

    def get_devices(self) -> Dict[str, DeviceInfo]:
        """Get current device information.

        Returns:
            Dictionary mapping BSSID to DeviceInfo.
        """
        with self._lock:
            return dict(self._devices)

    def get_device(self, bssid: str) -> Optional[DeviceInfo]:
        """Get information for a specific device.

        Args:
            bssid: MAC address of the device.

        Returns:
            DeviceInfo or None.
        """
        with self._lock:
            return self._devices.get(bssid)

    def get_active_bssids(self) -> List[str]:
        """Get list of currently active BSSIDs.

        Returns:
            List of BSSID strings.
        """
        with self._lock:
            return list(self._devices.keys())

    def get_smoothed_rssi(self, bssid: str) -> Optional[float]:
        """Get the exponentially smoothed RSSI for a device.

        Args:
            bssid: MAC address.

        Returns:
            Smoothed RSSI value or None.
        """
        with self._lock:
            es_filter = self._es_filters.get(bssid)
            if es_filter:
                return es_filter.get_smoothed()
        return None

    @property
    def is_scanning(self) -> bool:
        """Check if continuous scanning is active."""
        return self._scanning

    @property
    def scan_method(self) -> Optional[str]:
        """Get the current scan method name."""
        return self._scan_method

    @property
    def device_count(self) -> int:
        """Get the number of tracked devices."""
        with self._lock:
            return len(self._devices)

    def __repr__(self) -> str:
        return (f"WiFiScanner(platform={self._platform}, method={self._scan_method}, "
                f"devices={self.device_count}, simulated={self.simulated_mode})")
