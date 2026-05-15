"""
SenseWave - TUI Dashboard Module
TUI仪表板模块 - 使用curses库构建终端实时仪表板，
包含信号监控、设备状态、事件日志、生命体征和活动强度面板。
Windows平台使用模拟TUI。
"""

import logging
import os
import sys
import threading
import time
from typing import Any, Callable, Dict, List, Optional

from .utils import (
    ActivityLevel,
    Event,
    SignalBuffer,
    VitalSigns,
    colored,
    format_duration,
    format_timestamp,
    rssi_to_quality,
    setup_logger,
    Color,
    Style,
    is_windows,
)

logger = setup_logger("sensewave.dashboard")


# ============================================================================
# Windows Fallback TUI (Simulated)
# ============================================================================

class WindowsTUI:
    """Simulated TUI dashboard for Windows (no curses support)."""

    def __init__(
        self,
        refresh_interval: float = 2.0,
        max_log_lines: int = 15,
        on_data_request: Optional[Callable[[], Dict[str, Any]]] = None,
    ):
        """Initialize Windows TUI.

        Args:
            refresh_interval: Refresh interval in seconds.
            max_log_lines: Maximum event log lines.
            on_data_request: Callback to get current data.
        """
        self.refresh_interval = refresh_interval
        self.max_log_lines = max_log_lines
        self._on_data_request = on_data_request
        self._running = False
        self._stop_event = threading.Event()

    def start(self) -> None:
        """Start the simulated TUI."""
        self._running = True
        self._stop_event.clear()
        print(colored("\n  SenseWave Dashboard (Windows Mode)", Style.HEADER))
        print(colored("  Press Ctrl+C to stop\n", Style.DIM))

        try:
            while not self._stop_event.is_set():
                self._render()
                self._stop_event.wait(self.refresh_interval)
        except KeyboardInterrupt:
            pass
        finally:
            self._running = False
            print(colored("\n  Dashboard stopped.", Style.DIM))

    def stop(self) -> None:
        """Stop the TUI."""
        self._running = False
        self._stop_event.set()

    def _render(self) -> None:
        """Render one frame of the dashboard."""
        # Clear screen
        print("\033[2J\033[H", end="")

        data = {}
        if self._on_data_request:
            try:
                data = self._on_data_request()
            except Exception as e:
                logger.error(f"Data request error: {e}")

        devices = data.get("devices", {})
        events = data.get("events", [])
        vital = data.get("vital")
        activity = data.get("activity")
        presence = data.get("presence", {})
        scan_method = data.get("scan_method", "unknown")
        uptime = data.get("uptime", 0)

        # Header
        print(colored("=" * 70, Style.HEADER))
        print(colored("  SenseWave Dashboard", Style.HEADER))
        print(colored(f"  Method: {scan_method} | Devices: {len(devices)} | "
                      f"Uptime: {format_duration(uptime)}", Style.DIM))
        print(colored("=" * 70, Style.HEADER))
        print()

        # Device panel
        print(colored("  [Devices]", Style.HEADER))
        if devices:
            for bssid, info in list(devices.items())[:8]:
                ssid = info.get("ssid", "")
                rssi = info.get("rssi", -100)
                quality = rssi_to_quality(int(rssi))
                if quality >= 60:
                    q_color = Style.OK
                elif quality >= 30:
                    q_color = Style.WARNING
                else:
                    q_color = Style.ERROR
                present = presence.get(bssid, False)
                p_str = colored("P", Style.OK) if present else colored("-", Color.DIM)
                print(f"    {p_str} {ssid[:16]:<16} {bssid}  "
                      f"{colored(f'{rssi:.0f}dBm', q_color)} ({quality}%)")
        else:
            print("    No devices detected")
        print()

        # Activity panel
        print(colored("  [Activity]", Style.HEADER))
        if activity:
            level = activity.get("level", "unknown")
            intensity = activity.get("intensity", 0.0)
            bar_width = 30
            filled = int(intensity * bar_width)
            bar = "#" * filled + "-" * (bar_width - filled)
            print(f"    Level: {colored(level.upper(), Style.OK)}")
            print(f"    Intensity: [{bar}] {intensity:.2f}")
        else:
            print("    No activity data")
        print()

        # Vital signs panel
        print(colored("  [Vital Signs]", Style.HEADER))
        if vital and vital.get("is_valid", False):
            resp = vital.get("respiratory_rate")
            heart = vital.get("heart_rate")
            if resp is not None:
                print(f"    Respiratory: {resp:.1f} breaths/min")
            if heart is not None:
                print(f"    Heart Rate: {heart:.1f} bpm")
        else:
            print("    No valid readings")
        print()

        # Event log panel
        print(colored("  [Event Log]", Style.HEADER))
        recent_events = events[-self.max_log_lines:]
        if recent_events:
            for event in reversed(recent_events):
                ts = format_timestamp(event.get("timestamp", 0), "%H:%M:%S")
                severity = event.get("severity", "info")
                desc = event.get("description", "")[:50]
                sev_color = {
                    "info": Style.INFO,
                    "warning": Style.WARNING,
                    "error": Style.ERROR,
                }.get(severity, Style.DIM)
                print(f"    {colored(ts, Color.DIM)} {colored(f'[{severity}]', sev_color)} {desc}")
        else:
            print("    No events")
        print()

        sys.stdout.flush()

    @property
    def is_running(self) -> bool:
        """Check if TUI is running."""
        return self._running


# ============================================================================
# Curses TUI Dashboard
# ============================================================================

class CursesDashboard:
    """Full TUI dashboard using curses library."""

    def __init__(
        self,
        refresh_interval: float = 1.0,
        max_log_lines: int = 20,
        on_data_request: Optional[Callable[[], Dict[str, Any]]] = None,
    ):
        """Initialize curses dashboard.

        Args:
            refresh_interval: Refresh interval in seconds.
            max_log_lines: Maximum event log lines.
            on_data_request: Callback to get current data.
        """
        self.refresh_interval = refresh_interval
        self.max_log_lines = max_log_lines
        self._on_data_request = on_data_request
        self._running = False
        self._stop_event = threading.Event()
        self._stdscr = None

    def start(self) -> None:
        """Start the curses dashboard."""
        try:
            import curses
        except ImportError:
            logger.error("curses module not available")
            return

        self._running = True
        self._stop_event.clear()

        try:
            curses.wrapper(self._run)
        except Exception as e:
            logger.error(f"Dashboard error: {e}")
        finally:
            self._running = False

    def _run(self, stdscr: Any) -> None:
        """Main curses loop.

        Args:
            stdscr: Curses standard screen.
        """
        import curses

        self._stdscr = stdscr
        curses.curs_set(0)
        stdscr.nodelay(True)
        stdscr.timeout(int(self.refresh_interval * 1000))

        # Initialize colors
        curses.start_color()
        curses.use_default_colors()
        curses.init_pair(1, curses.COLOR_CYAN, -1)    # Header
        curses.init_pair(2, curses.COLOR_GREEN, -1)   # OK/Success
        curses.init_pair(3, curses.COLOR_YELLOW, -1)  # Warning
        curses.init_pair(4, curses.COLOR_RED, -1)     # Error
        curses.init_pair(5, curses.COLOR_BLUE, -1)    # Info
        curses.init_pair(6, curses.COLOR_MAGENTA, -1) # Accent
        curses.init_pair(7, curses.COLOR_WHITE, -1)   # Normal
        curses.init_pair(8, curses.COLOR_BLACK, curses.COLOR_WHITE)  # Reverse

        while self._running:
            key = stdscr.getch()
            if key == ord('q') or key == ord('Q'):
                break
            elif key == curses.KEY_RESIZE:
                pass  # Will be handled on next render

            self._render(stdscr)
            stdscr.refresh()

    def _render(self, stdscr: Any) -> None:
        """Render the dashboard.

        Args:
            stdscr: Curses standard screen.
        """
        import curses

        stdscr.clear()
        height, width = stdscr.getmaxyx()

        if width < 60 or height < 15:
            stdscr.addstr(0, 0, "Terminal too small. Minimum 60x15 required.", curses.A_BOLD)
            return

        # Get data
        data = {}
        if self._on_data_request:
            try:
                data = self._on_data_request()
            except Exception:
                pass

        devices = data.get("devices", {})
        events = data.get("events", [])
        vital = data.get("vital")
        activity = data.get("activity")
        presence = data.get("presence", {})
        scan_method = data.get("scan_method", "unknown")
        uptime = data.get("uptime", 0)

        row = 0

        # Header
        header = " SenseWave Dashboard "
        stdscr.addstr(row, 0, header, curses.color_pair(1) | curses.A_BOLD)
        info = f"Method: {scan_method} | Devices: {len(devices)} | Uptime: {format_duration(uptime)}"
        stdscr.addstr(row, len(header) + 2, info, curses.color_pair(7))
        row += 1

        # Separator
        stdscr.addstr(row, 0, "=" * (width - 1), curses.color_pair(1))
        row += 1

        # Left column: Devices + Activity
        left_col = 0
        col_width = width // 2 - 1

        # Device panel
        stdscr.addstr(row, left_col, "[Devices]", curses.color_pair(1) | curses.A_BOLD)
        row += 1

        device_list = list(devices.items())[:min(6, (height - 12) // 2)]
        for bssid, info in device_list:
            if row >= height - 2:
                break
            ssid = info.get("ssid", "")[:14]
            rssi = info.get("rssi", -100)
            quality = rssi_to_quality(int(rssi))
            present = presence.get(bssid, False)

            if quality >= 60:
                color = curses.color_pair(2)
            elif quality >= 30:
                color = curses.color_pair(3)
            else:
                color = curses.color_pair(4)

            p_mark = "+" if present else "-"
            line = f" {p_mark} {ssid:<14} {rssi:>5.0f}dBm {quality:>3}%"
            stdscr.addstr(row, left_col, line, color)
            row += 1

        if not device_list:
            stdscr.addstr(row, left_col, "  No devices", curses.color_pair(7))
            row += 1

        row += 1

        # Activity panel
        stdscr.addstr(row, left_col, "[Activity]", curses.color_pair(1) | curses.A_BOLD)
        row += 1

        if activity:
            level = activity.get("level", "unknown")
            intensity = activity.get("intensity", 0.0)
            bar_width = min(col_width - 20, 30)
            filled = int(intensity * bar_width)
            bar = "#" * filled + "-" * (bar_width - filled)

            level_color = {
                "stationary": curses.color_pair(7),
                "light": curses.color_pair(5),
                "moderate": curses.color_pair(3),
                "vigorous": curses.color_pair(4),
            }.get(level, curses.color_pair(7))

            stdscr.addstr(row, left_col, f"  Level: {level.upper()}", level_color | curses.A_BOLD)
            row += 1
            stdscr.addstr(row, left_col, f"  [{bar}] {intensity:.2f}", curses.color_pair(7))
            row += 1
        else:
            stdscr.addstr(row, left_col, "  No activity data", curses.color_pair(7))
            row += 1

        # Right column: Vital Signs + Event Log
        right_col = col_width + 2

        # Vital signs panel
        vit_row = 2
        stdscr.addstr(vit_row, right_col, "[Vital Signs]", curses.color_pair(1) | curses.A_BOLD)
        vit_row += 1

        if vital and vital.get("is_valid", False):
            resp = vital.get("respiratory_rate")
            heart = vital.get("heart_rate")
            if resp is not None:
                stdscr.addstr(vit_row, right_col, f"  Resp: {resp:.1f} breaths/min", curses.color_pair(2))
                vit_row += 1
            if heart is not None:
                stdscr.addstr(vit_row, right_col, f"  Heart: {heart:.1f} bpm", curses.color_pair(6))
                vit_row += 1
        else:
            stdscr.addstr(vit_row, right_col, "  No valid readings", curses.color_pair(7))
            vit_row += 1

        # Event log panel
        vit_row += 1
        stdscr.addstr(vit_row, right_col, "[Event Log]", curses.color_pair(1) | curses.A_BOLD)
        vit_row += 1

        recent_events = events[-self.max_log_lines:]
        for event in reversed(recent_events):
            if vit_row >= height - 2:
                break
            ts = format_timestamp(event.get("timestamp", 0), "%H:%M:%S")
            severity = event.get("severity", "info")
            desc = event.get("description", "")[:col_width - 18]

            sev_color = {
                "info": curses.color_pair(5),
                "warning": curses.color_pair(3),
                "error": curses.color_pair(4),
                "critical": curses.color_pair(4) | curses.A_BOLD,
            }.get(severity, curses.color_pair(7))

            line = f" {ts} [{severity:>7}] {desc}"
            stdscr.addstr(vit_row, right_col, line, sev_color)
            vit_row += 1

        if not recent_events:
            stdscr.addstr(vit_row, right_col, "  No events", curses.color_pair(7))

        # Footer
        stdscr.addstr(height - 1, 0, " [Q] Quit", curses.color_pair(7))

    def stop(self) -> None:
        """Stop the dashboard."""
        self._running = False
        self._stop_event.set()

    @property
    def is_running(self) -> bool:
        """Check if dashboard is running."""
        return self._running


# ============================================================================
# Dashboard Factory
# ============================================================================

def create_dashboard(
    refresh_interval: float = 1.0,
    max_log_lines: int = 20,
    on_data_request: Optional[Callable[[], Dict[str, Any]]] = None,
) -> Any:
    """Create the appropriate dashboard for the current platform.

    Args:
        refresh_interval: Refresh interval in seconds.
        max_log_lines: Maximum event log lines.
        on_data_request: Callback to get current data.

    Returns:
        Dashboard instance (CursesDashboard or WindowsTUI).
    """
    if is_windows():
        logger.info("Using Windows simulated TUI dashboard")
        return WindowsTUI(
            refresh_interval=refresh_interval,
            max_log_lines=max_log_lines,
            on_data_request=on_data_request,
        )
    else:
        logger.info("Using curses TUI dashboard")
        return CursesDashboard(
            refresh_interval=refresh_interval,
            max_log_lines=max_log_lines,
            on_data_request=on_data_request,
        )
