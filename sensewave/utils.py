"""
SenseWave - Lightweight WiFi Spatial Intelligence Sensing Engine
轻量级WiFi空间智能感知引擎

Utility module providing signal processing, math helpers, time formatting,
ANSI color output, and cross-platform utilities.
"""

import math
import os
import platform
import re
import statistics
import sys
import time
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Any, Deque, Dict, List, Optional, Tuple, Union


# ============================================================================
# ANSI Color Codes
# ============================================================================

class Color(str, Enum):
    """ANSI color codes for terminal output."""
    RESET = "\033[0m"
    BOLD = "\033[1m"
    DIM = "\033[2m"
    UNDERLINE = "\033[4m"
    BLINK = "\033[5m"
    REVERSE = "\033[7m"

    BLACK = "\033[30m"
    RED = "\033[31m"
    GREEN = "\033[32m"
    YELLOW = "\033[33m"
    BLUE = "\033[34m"
    MAGENTA = "\033[35m"
    CYAN = "\033[36m"
    WHITE = "\033[37m"

    BG_BLACK = "\033[40m"
    BG_RED = "\033[41m"
    BG_GREEN = "\033[42m"
    BG_YELLOW = "\033[43m"
    BG_BLUE = "\033[44m"
    BG_MAGENTA = "\033[45m"
    BG_CYAN = "\033[46m"
    BG_WHITE = "\033[47m"

    BRIGHT_BLACK = "\033[90m"
    BRIGHT_RED = "\033[91m"
    BRIGHT_GREEN = "\033[92m"
    BRIGHT_YELLOW = "\033[93m"
    BRIGHT_BLUE = "\033[94m"
    BRIGHT_MAGENTA = "\033[95m"
    BRIGHT_CYAN = "\033[96m"
    BRIGHT_WHITE = "\033[97m"


class Style(str, Enum):
    """Text style combinations."""
    HEADER = "\033[1;36m"
    OK = "\033[1;32m"
    WARNING = "\033[1;33m"
    ERROR = "\033[1;31m"
    INFO = "\033[1;34m"
    DIM = "\033[2m"
    SUCCESS = "\033[1;32m"
    FAIL = "\033[1;31m"


def colored(text: str, color: Union[Color, Style, str]) -> str:
    """Wrap text with ANSI color/style codes.

    Args:
        text: The text to colorize.
        color: A Color or Style enum value, or a raw ANSI escape string.

    Returns:
        Colorized text string.
    """
    if not _supports_color():
        return text
    code = color.value if isinstance(color, (Color, Style)) else str(color)
    return f"{code}{text}{Color.RESET.value}"


def _supports_color() -> bool:
    """Check if the terminal supports ANSI colors.

    Returns:
        True if terminal supports colors, False otherwise.
    """
    if os.environ.get("NO_COLOR"):
        return False
    if os.environ.get("TERM") in ("dumb", ""):
        return False
    if sys.platform == "win32":
        try:
            import ctypes
            kernel32 = ctypes.windll.kernel32
            return kernel32.GetConsoleMode(kernel32.GetStdHandle(-11)) & 0x0004 != 0
        except Exception:
            return os.environ.get("ANSICON") is not None or os.environ.get("WT_SESSION") is not None
    return True


# ============================================================================
# Signal Processing Utilities
# ============================================================================

@dataclass
class SignalSample:
    """Represents a single WiFi signal measurement sample."""
    bssid: str
    ssid: str
    rssi: float
    frequency: Optional[float] = None
    channel: Optional[int] = None
    timestamp: float = field(default_factory=time.time)
    noise: Optional[float] = None

    @property
    def timestamp_dt(self) -> datetime:
        """Get timestamp as datetime object."""
        return datetime.fromtimestamp(self.timestamp)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "bssid": self.bssid,
            "ssid": self.ssid,
            "rssi": self.rssi,
            "frequency": self.frequency,
            "channel": self.channel,
            "timestamp": self.timestamp,
            "noise": self.noise,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "SignalSample":
        """Create from dictionary."""
        return cls(
            bssid=data["bssid"],
            ssid=data.get("ssid", ""),
            rssi=float(data["rssi"]),
            frequency=data.get("frequency"),
            channel=data.get("channel"),
            timestamp=data.get("timestamp", time.time()),
            noise=data.get("noise"),
        )


class MovingAverage:
    """Moving average filter for signal smoothing."""

    def __init__(self, window_size: int = 5):
        """Initialize moving average filter.

        Args:
            window_size: Number of samples in the averaging window.
        """
        if window_size < 1:
            raise ValueError("Window size must be at least 1")
        self.window_size = window_size
        self._buffer: Deque[float] = deque(maxlen=window_size)

    def update(self, value: float) -> float:
        """Add a new value and return the current average.

        Args:
            value: New sample value.

        Returns:
            Current moving average.
        """
        self._buffer.append(value)
        return statistics.mean(self._buffer)

    def get_average(self) -> Optional[float]:
        """Get current average without adding a new value.

        Returns:
            Current average or None if buffer is empty.
        """
        if not self._buffer:
            return None
        return statistics.mean(self._buffer)

    def reset(self) -> None:
        """Clear the buffer."""
        self._buffer.clear()

    @property
    def count(self) -> int:
        """Number of samples in buffer."""
        return len(self._buffer)


class ExponentialSmoothing:
    """Exponential smoothing filter for signal processing."""

    def __init__(self, alpha: float = 0.3):
        """Initialize exponential smoothing filter.

        Args:
            alpha: Smoothing factor (0.0 to 1.0). Higher values give more
                   weight to recent observations.
        """
        if not 0.0 <= alpha <= 1.0:
            raise ValueError("Alpha must be between 0.0 and 1.0")
        self.alpha = alpha
        self._smoothed: Optional[float] = None
        self._initialized = False

    def update(self, value: float) -> float:
        """Add a new value and return the smoothed value.

        Args:
            value: New sample value.

        Returns:
            Smoothed value.
        """
        if not self._initialized:
            self._smoothed = value
            self._initialized = True
        else:
            self._smoothed = self.alpha * value + (1 - self.alpha) * self._smoothed
        return self._smoothed

    def get_smoothed(self) -> Optional[float]:
        """Get current smoothed value.

        Returns:
            Current smoothed value or None if not initialized.
        """
        return self._smoothed

    def reset(self) -> None:
        """Reset the filter state."""
        self._smoothed = None
        self._initialized = False


class SignalBuffer:
    """Circular buffer for storing signal samples with time-based queries."""

    def __init__(self, max_size: int = 1000, max_duration: float = 3600.0):
        """Initialize signal buffer.

        Args:
            max_size: Maximum number of samples to store.
            max_duration: Maximum duration in seconds to keep samples.
        """
        self.max_size = max_size
        self.max_duration = max_duration
        self._buffer: Dict[str, Deque[SignalSample]] = {}

    def add(self, sample: SignalSample) -> None:
        """Add a signal sample to the buffer.

        Args:
            sample: SignalSample to add.
        """
        bssid = sample.bssid
        if bssid not in self._buffer:
            self._buffer[bssid] = deque(maxlen=self.max_size)
        self._buffer[bssid].append(sample)
        self._cleanup(bssid)

    def add_batch(self, samples: List[SignalSample]) -> None:
        """Add multiple signal samples.

        Args:
            samples: List of SignalSample objects.
        """
        for sample in samples:
            self.add(sample)

    def get_latest(self, bssid: str) -> Optional[SignalSample]:
        """Get the latest sample for a BSSID.

        Args:
            bssid: MAC address of the access point.

        Returns:
            Latest SignalSample or None.
        """
        if bssid not in self._buffer or not self._buffer[bssid]:
            return None
        return self._buffer[bssid][-1]

    def get_history(
        self,
        bssid: str,
        duration: Optional[float] = None,
        count: Optional[int] = None,
    ) -> List[SignalSample]:
        """Get historical samples for a BSSID.

        Args:
            bssid: MAC address of the access point.
            duration: Time window in seconds (from now).
            count: Maximum number of samples.

        Returns:
            List of SignalSample objects.
        """
        if bssid not in self._buffer:
            return []
        samples = list(self._buffer[bssid])
        if duration is not None:
            cutoff = time.time() - duration
            samples = [s for s in samples if s.timestamp >= cutoff]
        if count is not None:
            samples = samples[-count:]
        return samples

    def get_rssi_series(self, bssid: str, duration: Optional[float] = None) -> List[float]:
        """Get RSSI values series for a BSSID.

        Args:
            bssid: MAC address of the access point.
            duration: Time window in seconds.

        Returns:
            List of RSSI values.
        """
        samples = self.get_history(bssid, duration=duration)
        return [s.rssi for s in samples]

    def get_all_bssids(self) -> List[str]:
        """Get all tracked BSSIDs.

        Returns:
            List of BSSID strings.
        """
        return list(self._buffer.keys())

    def _cleanup(self, bssid: str) -> None:
        """Remove expired samples."""
        if self.max_duration is None:
            return
        cutoff = time.time() - self.max_duration
        while self._buffer[bssid] and self._buffer[bssid][0].timestamp < cutoff:
            self._buffer[bssid].popleft()

    def clear(self) -> None:
        """Clear all buffered data."""
        self._buffer.clear()

    @property
    def total_samples(self) -> int:
        """Total number of samples across all BSSIDs."""
        return sum(len(buf) for buf in self._buffer.values())


# ============================================================================
# Math Utilities
# ============================================================================

def rssi_to_distance(rssi: float, ref_rssi: float = -40.0, path_loss_exp: float = 2.7) -> float:
    """Convert RSSI to estimated distance using log-distance path loss model.

    Args:
        rssi: Received signal strength indicator in dBm.
        ref_rssi: RSSI at reference distance (1 meter) in dBm.
        path_loss_exp: Path loss exponent (typically 2.0-4.0).

    Returns:
        Estimated distance in meters.
    """
    if rssi >= 0:
        return 0.0
    try:
        ratio = ref_rssi - rssi
        if ratio <= 0:
            return 0.1
        distance = 10.0 ** (ratio / (10.0 * path_loss_exp))
        return max(0.1, min(distance, 100.0))
    except (ValueError, OverflowError):
        return 0.1


def rssi_to_quality(rssi: float) -> int:
    """Convert RSSI to signal quality percentage.

    Args:
        rssi: Received signal strength indicator in dBm.

    Returns:
        Signal quality as percentage (0-100).
    """
    if rssi >= -30:
        return 100
    elif rssi >= -50:
        return int(80 + (rssi + 50) * (20 / 20))
    elif rssi >= -60:
        return int(60 + (rssi + 60) * (20 / 10))
    elif rssi >= -70:
        return int(40 + (rssi + 70) * (20 / 10))
    elif rssi >= -80:
        return int(20 + (rssi + 80) * (20 / 10))
    else:
        return max(0, int((rssi + 90) * (20 / 10)))


def calculate_variance(values: List[float]) -> float:
    """Calculate the variance of a list of values.

    Args:
        values: List of numeric values.

    Returns:
        Variance, or 0.0 if list is empty or has one element.
    """
    if len(values) < 2:
        return 0.0
    return statistics.variance(values)


def calculate_stddev(values: List[float]) -> float:
    """Calculate the standard deviation of a list of values.

    Args:
        values: List of numeric values.

    Returns:
        Standard deviation, or 0.0 if list is empty or has one element.
    """
    if len(values) < 2:
        return 0.0
    return statistics.stdev(values)


def calculate_percentile(values: List[float], percentile: float) -> float:
    """Calculate a percentile of a list of values.

    Args:
        values: List of numeric values.
        percentile: Percentile to calculate (0-100).

    Returns:
        Percentile value.
    """
    if not values:
        return 0.0
    sorted_vals = sorted(values)
    n = len(sorted_vals)
    k = (percentile / 100.0) * (n - 1)
    f = math.floor(k)
    c = math.ceil(k)
    if f == c:
        return sorted_vals[int(k)]
    d0 = sorted_vals[int(f)] * (c - k)
    d1 = sorted_vals[int(c)] * (k - f)
    return d0 + d1


def clamp(value: float, min_val: float, max_val: float) -> float:
    """Clamp a value between min and max.

    Args:
        value: Input value.
        min_val: Minimum allowed value.
        max_val: Maximum allowed value.

    Returns:
        Clamped value.
    """
    return max(min_val, min(value, max_val))


def normalize(values: List[float]) -> List[float]:
    """Normalize values to [0, 1] range.

    Args:
        values: List of numeric values.

    Returns:
        Normalized list.
    """
    if not values:
        return []
    min_val = min(values)
    max_val = max(values)
    if max_val == min_val:
        return [0.5] * len(values)
    return [(v - min_val) / (max_val - min_val) for v in values]


def low_pass_filter(value: float, prev_value: float, alpha: float = 0.3) -> float:
    """Simple one-pole low-pass filter.

    Args:
        value: Current input value.
        prev_value: Previous filtered output.
        alpha: Filter coefficient (0.0-1.0).

    Returns:
        Filtered value.
    """
    return alpha * value + (1 - alpha) * prev_value


def peak_detect(values: List[float], threshold: float = 0.0) -> List[int]:
    """Detect peaks in a list of values.

    Args:
        values: List of numeric values.
        threshold: Minimum peak height.

    Returns:
        List of indices where peaks were detected.
    """
    peaks = []
    for i in range(1, len(values) - 1):
        if values[i] > values[i - 1] and values[i] > values[i + 1]:
            if values[i] >= threshold:
                peaks.append(i)
    return peaks


def zero_crossing_rate(values: List[float]) -> float:
    """Calculate the zero-crossing rate of a signal.

    Args:
        values: List of numeric values.

    Returns:
        Zero-crossing rate (0.0 to 1.0).
    """
    if len(values) < 2:
        return 0.0
    mean_val = statistics.mean(values)
    crossings = sum(
        1 for i in range(1, len(values))
        if (values[i] - mean_val) * (values[i - 1] - mean_val) < 0
    )
    return crossings / (len(values) - 1)


# ============================================================================
# Time Utilities
# ============================================================================

def format_timestamp(ts: Optional[float] = None, fmt: str = "%Y-%m-%d %H:%M:%S") -> str:
    """Format a Unix timestamp to a human-readable string.

    Args:
        ts: Unix timestamp. Uses current time if None.
        fmt: strftime format string.

    Returns:
        Formatted time string.
    """
    if ts is None:
        ts = time.time()
    dt = datetime.fromtimestamp(ts)
    return dt.strftime(fmt)


def format_duration(seconds: float) -> str:
    """Format a duration in seconds to a human-readable string.

    Args:
        seconds: Duration in seconds.

    Returns:
        Formatted duration string (e.g., "1h 23m 45s").
    """
    if seconds < 0:
        seconds = 0
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    parts = []
    if hours > 0:
        parts.append(f"{hours}h")
    if minutes > 0:
        parts.append(f"{minutes}m")
    parts.append(f"{secs}s")
    return " ".join(parts)


def parse_duration(duration_str: str) -> float:
    """Parse a duration string to seconds.

    Args:
        duration_str: Duration string (e.g., "1h", "30m", "45s", "1h30m").

    Returns:
        Duration in seconds.

    Raises:
        ValueError: If the format is invalid.
    """
    total = 0.0
    pattern = r"(\d+(?:\.\d+)?)\s*([hms])"
    matches = re.findall(pattern, duration_str.lower())
    if not matches:
        raise ValueError(f"Invalid duration format: {duration_str}")
    for value, unit in matches:
        if unit == "h":
            total += float(value) * 3600
        elif unit == "m":
            total += float(value) * 60
        elif unit == "s":
            total += float(value)
    return total


def timestamp_now() -> float:
    """Get current Unix timestamp.

    Returns:
        Current time as float.
    """
    return time.time()


def datetime_now() -> datetime:
    """Get current datetime.

    Returns:
        Current datetime object.
    """
    return datetime.now()


# ============================================================================
# Cross-Platform Utilities
# ============================================================================

def get_platform() -> str:
    """Get the current operating system platform.

    Returns:
        Platform string: 'linux', 'darwin', or 'windows'.
    """
    system = platform.system().lower()
    if system == "linux":
        return "linux"
    elif system == "darwin":
        return "darwin"
    elif system == "windows":
        return "windows"
    return "unknown"


def is_linux() -> bool:
    """Check if running on Linux."""
    return get_platform() == "linux"


def is_macos() -> bool:
    """Check if running on macOS."""
    return get_platform() == "darwin"


def is_windows() -> bool:
    """Check if running on Windows."""
    return get_platform() == "windows"


def run_command(
    cmd: List[str],
    timeout: float = 10.0,
    capture_output: bool = True,
) -> Tuple[int, str, str]:
    """Run a system command and return exit code, stdout, stderr.

    Args:
        cmd: Command and arguments as a list.
        timeout: Command timeout in seconds.
        capture_output: Whether to capture stdout/stderr.

    Returns:
        Tuple of (exit_code, stdout, stderr).
    """
    import subprocess
    try:
        result = subprocess.run(
            cmd,
            capture_output=capture_output,
            text=True,
            timeout=timeout,
            shell=is_windows(),
        )
        return result.returncode, result.stdout or "", result.stderr or ""
    except subprocess.TimeoutExpired:
        return -1, "", "Command timed out"
    except FileNotFoundError:
        return -1, "", f"Command not found: {cmd[0]}"
    except Exception as e:
        return -1, "", str(e)


def command_exists(cmd: str) -> bool:
    """Check if a command exists on the system.

    Args:
        cmd: Command name to check.

    Returns:
        True if command exists, False otherwise.
    """
    import shutil
    return shutil.which(cmd) is not None


# ============================================================================
# Data Structures
# ============================================================================

@dataclass
class DeviceInfo:
    """Information about a WiFi device (access point or station)."""
    bssid: str
    ssid: str = ""
    rssi: float = -100.0
    frequency: Optional[float] = None
    channel: Optional[int] = None
    signal_quality: int = 0
    first_seen: float = 0.0
    last_seen: float = 0.0
    sample_count: int = 0
    avg_rssi: float = -100.0
    rssi_stddev: float = 0.0

    def __post_init__(self):
        """Initialize derived fields."""
        if self.first_seen == 0.0:
            self.first_seen = time.time()
        if self.last_seen == 0.0:
            self.last_seen = time.time()
        if self.signal_quality == 0:
            self.signal_quality = rssi_to_quality(self.rssi)

    def update(self, rssi: float) -> None:
        """Update device with new RSSI reading.

        Args:
            rssi: New RSSI value.
        """
        self.rssi = rssi
        self.last_seen = time.time()
        self.sample_count += 1
        self.signal_quality = rssi_to_quality(rssi)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "bssid": self.bssid,
            "ssid": self.ssid,
            "rssi": self.rssi,
            "frequency": self.frequency,
            "channel": self.channel,
            "signal_quality": self.signal_quality,
            "first_seen": self.first_seen,
            "last_seen": self.last_seen,
            "sample_count": self.sample_count,
            "avg_rssi": self.avg_rssi,
            "rssi_stddev": self.rssi_stddev,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "DeviceInfo":
        """Create from dictionary."""
        return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})


@dataclass
class Location:
    """Estimated location coordinates."""
    x: float = 0.0
    y: float = 0.0
    confidence: float = 0.0
    timestamp: float = field(default_factory=time.time)

    def distance_to(self, other: "Location") -> float:
        """Calculate Euclidean distance to another location.

        Args:
            other: Another Location object.

        Returns:
            Distance in meters.
        """
        return math.sqrt((self.x - other.x) ** 2 + (self.y - other.y) ** 2)


@dataclass
class ActivityLevel:
    """Activity level classification."""
    level: str = "unknown"
    intensity: float = 0.0
    confidence: float = 0.0
    timestamp: float = field(default_factory=time.time)

    LEVELS = ["stationary", "light", "moderate", "vigorous", "unknown"]

    @classmethod
    def from_intensity(cls, intensity: float) -> "ActivityLevel":
        """Create ActivityLevel from intensity value.

        Args:
            intensity: Activity intensity (0.0 to 1.0).

        Returns:
            ActivityLevel with appropriate classification.
        """
        intensity = clamp(intensity, 0.0, 1.0)
        if intensity < 0.1:
            level = "stationary"
            confidence = 0.9
        elif intensity < 0.3:
            level = "light"
            confidence = 0.8
        elif intensity < 0.6:
            level = "moderate"
            confidence = 0.7
        else:
            level = "vigorous"
            confidence = 0.6
        return cls(level=level, intensity=intensity, confidence=confidence)


@dataclass
class VitalSigns:
    """Estimated vital signs from WiFi signal analysis."""
    respiratory_rate: Optional[float] = None
    heart_rate: Optional[float] = None
    respiratory_confidence: float = 0.0
    heart_confidence: float = 0.0
    timestamp: float = field(default_factory=time.time)
    is_valid: bool = False

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "respiratory_rate": self.respiratory_rate,
            "heart_rate": self.heart_rate,
            "respiratory_confidence": self.respiratory_confidence,
            "heart_confidence": self.heart_confidence,
            "timestamp": self.timestamp,
            "is_valid": self.is_valid,
        }


@dataclass
class Event:
    """Represents a detected event."""
    event_type: str
    description: str
    timestamp: float = field(default_factory=time.time)
    severity: str = "info"
    device_bssid: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

    SEVERITY_LEVELS = ["info", "warning", "error", "critical"]

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "event_type": self.event_type,
            "description": self.description,
            "timestamp": self.timestamp,
            "severity": self.severity,
            "device_bssid": self.device_bssid,
            "metadata": self.metadata,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Event":
        """Create from dictionary."""
        return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})


# ============================================================================
# Logging Utilities
# ============================================================================

def setup_logger(
    name: str,
    level: str = "INFO",
    log_file: Optional[str] = None,
    format_str: Optional[str] = None,
) -> "logging.Logger":
    """Set up a logger with console and optional file output.

    Args:
        name: Logger name.
        level: Log level (DEBUG, INFO, WARNING, ERROR, CRITICAL).
        log_file: Optional file path for log output.
        format_str: Custom format string.

    Returns:
        Configured logger instance.
    """
    import logging
    logger = logging.getLogger(name)
    logger.setLevel(getattr(logging, level.upper(), logging.INFO))

    if format_str is None:
        format_str = "%(asctime)s [%(levelname)s] %(name)s: %(message)s"

    formatter = logging.Formatter(format_str)

    # Console handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

    # File handler
    if log_file:
        try:
            os.makedirs(os.path.dirname(log_file), exist_ok=True)
            file_handler = logging.FileHandler(log_file, encoding="utf-8")
            file_handler.setFormatter(formatter)
            logger.addHandler(file_handler)
        except (OSError, IOError) as e:
            logger.warning(f"Could not create log file {log_file}: {e}")

    return logger


# ============================================================================
# Print Utilities
# ============================================================================

def print_header(text: str, width: int = 60) -> None:
    """Print a styled header.

    Args:
        text: Header text.
        width: Total width of the header line.
    """
    padding = width - len(text) - 4
    left_pad = padding // 2
    right_pad = padding - left_pad
    line = f"{'=' * left_pad} {text} {'=' * right_pad}"
    print(colored(line, Style.HEADER))


def print_success(text: str) -> None:
    """Print a success message.

    Args:
        text: Message text.
    """
    print(f"  {colored('[OK]', Style.OK)} {text}")


def print_warning(text: str) -> None:
    """Print a warning message.

    Args:
        text: Message text.
    """
    print(f"  {colored('[WARN]', Style.WARNING)} {text}")


def print_error(text: str) -> None:
    """Print an error message.

    Args:
        text: Message text.
    """
    print(f"  {colored('[ERR]', Style.ERROR)} {text}")


def print_info(text: str) -> None:
    """Print an info message.

    Args:
        text: Message text.
    """
    print(f"  {colored('[INFO]', Style.INFO)} {text}")


def print_table(headers: List[str], rows: List[List[str]], widths: Optional[List[int]] = None) -> None:
    """Print a formatted table.

    Args:
        headers: Column headers.
        rows: Table rows.
        widths: Optional column widths. Auto-calculated if None.
    """
    if not headers or not rows:
        return

    if widths is None:
        widths = []
        for i, header in enumerate(headers):
            col_width = len(header)
            for row in rows:
                if i < len(row):
                    col_width = max(col_width, len(str(row[i])))
            widths.append(col_width + 2)

    # Header row
    header_line = ""
    for i, header in enumerate(headers):
        w = widths[i] if i < len(widths) else len(header) + 2
        header_line += f"{header:<{w}}"
    print(colored(header_line, Style.HEADER))

    # Separator
    sep = "-" * sum(widths[:len(headers)])
    print(colored(sep, Color.DIM))

    # Data rows
    for row in rows:
        line = ""
        for i, cell in enumerate(row):
            w = widths[i] if i < len(widths) else len(str(cell)) + 2
            line += f"{str(cell):<{w}}"
        print(line)


def progress_bar(current: int, total: int, width: int = 40, prefix: str = "") -> str:
    """Generate a progress bar string.

    Args:
        current: Current progress value.
        total: Total value.
        width: Bar width in characters.
        prefix: Text prefix.

    Returns:
        Progress bar string.
    """
    if total <= 0:
        return f"{prefix} [{'?' * width}] ?%"
    pct = current / total
    filled = int(width * pct)
    bar = colored("#" * filled, Color.GREEN) + colored("-" * (width - filled), Color.DIM)
    return f"{prefix} [{bar}] {pct:.1%}"
