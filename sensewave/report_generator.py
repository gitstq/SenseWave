"""
SenseWave - Report Generator Module
可视化报告模块 - 生成ASCII终端图表、HTML可视化报告、日报/周报、
信号热力图和活动时间线。
"""

import html
import json
import logging
import math
import os
import time
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple

from .utils import (
    ActivityLevel,
    Event,
    SignalBuffer,
    SignalSample,
    VitalSigns,
    clamp,
    colored,
    format_timestamp,
    normalize,
    rssi_to_quality,
    setup_logger,
    Color,
    Style,
)

logger = setup_logger("sensewave.report")


# ============================================================================
# ASCII Chart Generator
# ============================================================================

class ASCIIChart:
    """Generate ASCII-based charts for terminal output."""

    @staticmethod
    def line_chart(
        values: List[float],
        width: int = 60,
        height: int = 15,
        title: str = "",
        labels: Optional[List[str]] = None,
        y_label: str = "",
    ) -> str:
        """Generate an ASCII line chart.

        Args:
            values: Data values to plot.
            width: Chart width in characters.
            height: Chart height in rows.
            title: Chart title.
            labels: X-axis labels.
            y_label: Y-axis label.

        Returns:
            ASCII chart string.
        """
        if not values:
            return f"  {title}: No data"

        lines = []
        if title:
            lines.append(f"  {title}")
            lines.append("")

        min_val = min(values)
        max_val = max(values)
        val_range = max_val - min_val
        if val_range == 0:
            val_range = 1.0

        # Create chart grid
        chart_rows = [[" " for _ in range(width)] for _ in range(height)]

        # Plot data points
        num_points = len(values)
        for i, val in enumerate(values):
            x = int(i * (width - 1) / max(num_points - 1, 1))
            y = height - 1 - int((val - min_val) / val_range * (height - 1))
            y = max(0, min(y, height - 1))
            chart_rows[y][x] = "*"

        # Draw chart with Y-axis labels
        for row_idx, row in enumerate(chart_rows):
            y_val = max_val - (row_idx / (height - 1)) * val_range
            y_label_str = f"{y_val:>7.1f} |"
            line = y_label_str + "".join(row)
            lines.append(line)

        # X-axis
        lines.append(f"{'':>8} +" + "-" * width)

        # X-axis labels
        if labels and len(labels) <= width:
            label_line = f"{'':>8}  " + " ".join(labels[:width])
            lines.append(label_line)

        if y_label:
            lines.append(f"  [{y_label}]")

        return "\n".join(lines)

    @staticmethod
    def bar_chart(
        values: List[float],
        labels: Optional[List[str]] = None,
        width: int = 40,
        title: str = "",
        color_func=None,
    ) -> str:
        """Generate an ASCII horizontal bar chart.

        Args:
            values: Data values.
            labels: Bar labels.
            width: Maximum bar width.
            title: Chart title.
            color_func: Optional function to colorize bars.

        Returns:
            ASCII bar chart string.
        """
        if not values:
            return f"  {title}: No data"

        lines = []
        if title:
            lines.append(f"  {title}")
            lines.append("")

        max_val = max(values) if values else 1.0
        if max_val == 0:
            max_val = 1.0

        for i, val in enumerate(values):
            label = labels[i] if labels and i < len(labels) else f"#{i}"
            bar_len = int((val / max_val) * width)
            bar_len = max(0, min(bar_len, width))

            bar_char = "#"
            if color_func:
                bar_str = color_func(bar_char * bar_len)
            else:
                bar_str = colored(bar_char * bar_len, Color.GREEN)

            line = f"  {label:<15} {bar_str} {val:.1f}"
            lines.append(line)

        return "\n".join(lines)

    @staticmethod
    def heatmap(
        data: List[List[float]],
        width: int = 60,
        height: int = 20,
        title: str = "",
        x_labels: Optional[List[str]] = None,
        y_labels: Optional[List[str]] = None,
    ) -> str:
        """Generate an ASCII heatmap.

        Args:
            data: 2D data grid.
            width: Maximum width.
            height: Maximum height.
            title: Chart title.
            x_labels: X-axis labels.
            y_labels: Y-axis labels.

        Returns:
            ASCII heatmap string.
        """
        if not data or not data[0]:
            return f"  {title}: No data"

        lines = []
        if title:
            lines.append(f"  {title}")
            lines.append("")

        # Heatmap characters (density)
        chars = " .:-=+*#%@"

        rows = len(data)
        cols = len(data[0])

        # Find min/max
        flat = [v for row in data for v in row]
        min_val = min(flat)
        max_val = max(flat)
        val_range = max_val - min_val
        if val_range == 0:
            val_range = 1.0

        # Render heatmap
        for row_idx in range(min(rows, height)):
            y_label = y_labels[row_idx] if y_labels and row_idx < len(y_labels) else ""
            y_str = f"  {y_label:<5}" if y_label else "        "

            row_data = data[row_idx][:width]
            row_str = ""
            for val in row_data:
                normalized = (val - min_val) / val_range
                char_idx = min(int(normalized * (len(chars) - 1)), len(chars) - 1)
                row_str += chars[char_idx]

            lines.append(f"{y_str} {row_str}")

        # X-axis labels
        if x_labels:
            label_str = "        "
            for label in x_labels[:width]:
                label_str += label[0] if label else " "
            lines.append(label_str)

        # Legend
        lines.append(f"  Min: {min_val:.1f}  Max: {max_val:.1f}")
        lines.append(f"  Density: {chars}")

        return "\n".join(lines)

    @staticmethod
    def gauge(value: float, max_val: float = 100.0, width: int = 30, label: str = "") -> str:
        """Generate an ASCII gauge/meter.

        Args:
            value: Current value.
            max_val: Maximum value.
            width: Gauge width.
            label: Gauge label.

        Returns:
            ASCII gauge string.
        """
        pct = clamp(value / max_val, 0.0, 1.0)
        filled = int(pct * width)
        empty = width - filled

        if pct >= 0.8:
            color = Color.GREEN
        elif pct >= 0.5:
            color = Color.YELLOW
        else:
            color = Color.RED

        bar = colored("#" * filled, color) + colored("-" * empty, Color.DIM)
        return f"  {label:<15} [{bar}] {value:.1f}/{max_val:.1f} ({pct:.0%})"


# ============================================================================
# Activity Timeline
# ============================================================================

class ActivityTimeline:
    """Generate ASCII activity timeline."""

    @staticmethod
    def render(
        activities: List[ActivityLevel],
        width: int = 60,
        title: str = "Activity Timeline",
    ) -> str:
        """Render activity timeline as ASCII art.

        Args:
            activities: List of ActivityLevel objects.
            width: Timeline width.
            title: Timeline title.

        Returns:
            ASCII timeline string.
        """
        if not activities:
            return f"  {title}: No data"

        lines = []
        lines.append(f"  {title}")
        lines.append("")

        level_chars = {
            "stationary": ".",
            "light": "~",
            "moderate": "=",
            "vigorous": "#",
            "unknown": "?",
        }
        level_colors = {
            "stationary": Color.DIM,
            "light": Color.CYAN,
            "moderate": Color.YELLOW,
            "vigorous": Color.RED,
            "unknown": Color.DIM,
        }

        # Build timeline row
        timeline = ""
        for activity in activities:
            char = level_chars.get(activity.level, "?")
            color = level_colors.get(activity.level, Color.DIM)
            timeline += colored(char, color)

        # Truncate or pad to width
        if len(timeline) > width:
            timeline = timeline[:width]
        else:
            timeline = timeline.ljust(width)

        lines.append(f"  {timeline}")
        lines.append("")

        # Legend
        lines.append("  Legend:")
        for level, char in level_chars.items():
            color = level_colors.get(level, Color.DIM)
            lines.append(f"    {colored(char, color)} = {level}")

        # Time range
        if len(activities) >= 2:
            start = format_timestamp(activities[0].timestamp, "%H:%M:%S")
            end = format_timestamp(activities[-1].timestamp, "%H:%M:%S")
            lines.append(f"  Time: {start} - {end}")

        return "\n".join(lines)


# ============================================================================
# HTML Report Generator
# ============================================================================

class HTMLReportGenerator:
    """Generate comprehensive HTML visualization reports."""

    def __init__(
        self,
        output_dir: str = "reports",
        report_title: str = "SenseWave Report",
        include_charts: bool = True,
        include_heatmap: bool = True,
    ):
        """Initialize HTML report generator.

        Args:
            output_dir: Directory for output files.
            report_title: Report title.
            include_charts: Whether to include charts.
            include_heatmap: Whether to include heatmaps.
        """
        self.output_dir = output_dir
        self.report_title = report_title
        self.include_charts = include_charts
        self.include_heatmap = include_heatmap

    def generate_report(
        self,
        signal_data: Optional[List[Dict[str, Any]]] = None,
        events: Optional[List[Dict[str, Any]]] = None,
        vital_data: Optional[List[Dict[str, Any]]] = None,
        activity_data: Optional[List[Dict[str, Any]]] = None,
        stats: Optional[Dict[str, Any]] = None,
        report_type: str = "daily",
    ) -> Optional[str]:
        """Generate a complete HTML report.

        Args:
            signal_data: Signal sample data.
            events: Event data.
            vital_data: Vital signs data.
            activity_data: Activity level data.
            stats: Summary statistics.
            report_type: Report type ('daily', 'weekly', 'custom').

        Returns:
            Path to generated HTML file, or None on failure.
        """
        os.makedirs(self.output_dir, exist_ok=True)

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"report_{report_type}_{timestamp}.html"
        filepath = os.path.join(self.output_dir, filename)

        html_content = self._build_html(
            signal_data=signal_data,
            events=events,
            vital_data=vital_data,
            activity_data=activity_data,
            stats=stats,
            report_type=report_type,
        )

        try:
            with open(filepath, "w", encoding="utf-8") as f:
                f.write(html_content)
            logger.info(f"HTML report generated: {filepath}")
            return filepath
        except (IOError, OSError) as e:
            logger.error(f"Failed to write report: {e}")
            return None

    def _build_html(
        self,
        signal_data: Optional[List[Dict[str, Any]]],
        events: Optional[List[Dict[str, Any]]],
        vital_data: Optional[List[Dict[str, Any]]],
        activity_data: Optional[List[Dict[str, Any]]],
        stats: Optional[Dict[str, Any]],
        report_type: str,
    ) -> str:
        """Build the complete HTML report content.

        Args:
            signal_data: Signal sample data.
            events: Event data.
            vital_data: Vital signs data.
            activity_data: Activity level data.
            stats: Summary statistics.
            report_type: Report type.

        Returns:
            Complete HTML string.
        """
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        # Build sections
        sections = []

        # Summary section
        if stats:
            sections.append(self._build_summary_section(stats))

        # Signal charts section
        if signal_data and self.include_charts:
            sections.append(self._build_signal_section(signal_data))

        # Vital signs section
        if vital_data:
            sections.append(self._build_vital_section(vital_data))

        # Activity section
        if activity_data:
            sections.append(self._build_activity_section(activity_data))

        # Events section
        if events:
            sections.append(self._build_events_section(events))

        # Heatmap section
        if signal_data and self.include_heatmap:
            sections.append(self._build_heatmap_section(signal_data))

        content = "\n".join(sections)

        return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{html.escape(self.report_title)}</title>
    <style>
        {self._get_css()}
    </style>
</head>
<body>
    <div class="container">
        <header>
            <h1>{html.escape(self.report_title)}</h1>
            <p class="subtitle">SenseWave - WiFi Spatial Intelligence Sensing Engine</p>
            <p class="meta">Report Type: {report_type} | Generated: {now}</p>
        </header>
        {content}
        <footer>
            <p>SenseWave Report - Generated automatically</p>
        </footer>
    </div>
    <script>
        {self._get_js()}
    </script>
</body>
</html>"""

    def _build_summary_section(self, stats: Dict[str, Any]) -> str:
        """Build summary statistics section.

        Args:
            stats: Statistics dictionary.

        Returns:
            HTML section string.
        """
        cards = ""
        stat_items = [
            ("Total Samples", stats.get("signal_samples_count", 0)),
            ("Total Events", stats.get("events_count", 0)),
            ("Unique Devices", stats.get("unique_devices", 0)),
            ("Vital Readings", stats.get("vital_signs_count", 0)),
            ("DB Size", f"{stats.get('db_size_mb', 0):.2f} MB"),
        ]

        for label, value in stat_items:
            cards += f"""
            <div class="stat-card">
                <div class="stat-value">{html.escape(str(value))}</div>
                <div class="stat-label">{html.escape(label)}</div>
            </div>"""

        return f"""
        <section class="section">
            <h2>Summary</h2>
            <div class="stat-grid">{cards}</div>
        </section>"""

    def _build_signal_section(self, signal_data: List[Dict[str, Any]]) -> str:
        """Build signal charts section.

        Args:
            signal_data: Signal data.

        Returns:
            HTML section string.
        """
        # Group by BSSID
        devices: Dict[str, List[Dict[str, Any]]] = {}
        for sample in signal_data:
            bssid = sample.get("bssid", "unknown")
            if bssid not in devices:
                devices[bssid] = []
            devices[bssid].append(sample)

        charts_html = ""
        for bssid, samples in list(devices.items())[:5]:  # Top 5 devices
            ssid = samples[0].get("ssid", bssid) if samples else bssid
            rssi_values = [s.get("rssi", -100) for s in samples]
            data_json = json.dumps(rssi_values)

            charts_html += f"""
            <div class="chart-container">
                <h3>{html.escape(ssid)} ({html.escape(bssid)})</h3>
                <canvas id="chart_{bssid.replace(':', '')}" width="600" height="200"></canvas>
                <script>
                    drawLineChart('chart_{bssid.replace(':', '')}', {data_json}, 'RSSI (dBm)', '#3498db');
                </script>
            </div>"""

        return f"""
        <section class="section">
            <h2>Signal Analysis</h2>
            <div class="charts-grid">{charts_html}</div>
        </section>"""

    def _build_vital_section(self, vital_data: List[Dict[str, Any]]) -> str:
        """Build vital signs section.

        Args:
            vital_data: Vital signs data.

        Returns:
            HTML section string.
        """
        valid_vitals = [v for v in vital_data if v.get("is_valid", False)]
        if not valid_vitals:
            return """
            <section class="section">
                <h2>Vital Signs</h2>
                <p class="no-data">No valid vital sign readings available.</p>
            </section>"""

        resp_rates = [v.get("respiratory_rate") for v in valid_vitals if v.get("respiratory_rate")]
        heart_rates = [v.get("heart_rate") for v in valid_vitals if v.get("heart_rate")]

        avg_resp = sum(resp_rates) / len(resp_rates) if resp_rates else 0
        avg_heart = sum(heart_rates) / len(heart_rates) if heart_rates else 0

        resp_json = json.dumps(resp_rates)
        heart_json = json.dumps(heart_rates)

        return f"""
        <section class="section">
            <h2>Vital Signs Estimation</h2>
            <div class="vital-grid">
                <div class="vital-card">
                    <h3>Respiratory Rate</h3>
                    <div class="vital-value">{avg_resp:.1f}</div>
                    <div class="vital-unit">breaths/min</div>
                    <canvas id="resp_chart" width="300" height="150"></canvas>
                    <script>drawLineChart('resp_chart', {resp_json}, 'Rate', '#e74c3c');</script>
                </div>
                <div class="vital-card">
                    <h3>Heart Rate</h3>
                    <div class="vital-value">{avg_heart:.1f}</div>
                    <div class="vital-unit">bpm</div>
                    <canvas id="heart_chart" width="300" height="150"></canvas>
                    <script>drawLineChart('heart_chart', {heart_json}, 'Rate', '#2ecc71');</script>
                </div>
            </div>
            <p class="disclaimer">Note: Vital signs are estimated from WiFi signal analysis and may not be accurate.</p>
        </section>"""

    def _build_activity_section(self, activity_data: List[Dict[str, Any]]) -> str:
        """Build activity analysis section.

        Args:
            activity_data: Activity level data.

        Returns:
            HTML section string.
        """
        if not activity_data:
            return ""

        # Count activity levels
        level_counts: Dict[str, int] = {}
        for a in activity_data:
            level = a.get("level", "unknown")
            level_counts[level] = level_counts.get(level, 0) + 1

        total = len(activity_data)
        bars_html = ""
        colors = {
            "stationary": "#95a5a6",
            "light": "#3498db",
            "moderate": "#f39c12",
            "vigorous": "#e74c3c",
            "unknown": "#bdc3c7",
        }

        for level, count in sorted(level_counts.items()):
            pct = (count / total * 100) if total > 0 else 0
            color = colors.get(level, "#bdc3c7")
            bars_html += f"""
            <div class="activity-bar">
                <span class="activity-label">{html.escape(level)}</span>
                <div class="bar-bg">
                    <div class="bar-fill" style="width: {pct:.1f}%; background-color: {color};"></div>
                </div>
                <span class="activity-pct">{pct:.1f}%</span>
            </div>"""

        return f"""
        <section class="section">
            <h2>Activity Analysis</h2>
            <div class="activity-chart">{bars_html}</div>
        </section>"""

    def _build_events_section(self, events: List[Dict[str, Any]]) -> str:
        """Build events section.

        Args:
            events: Event data.

        Returns:
            HTML section string.
        """
        rows_html = ""
        severity_colors = {
            "info": "#3498db",
            "warning": "#f39c12",
            "error": "#e74c3c",
            "critical": "#c0392b",
        }

        for event in events[-20:]:  # Last 20 events
            ts = format_timestamp(event.get("timestamp", 0))
            severity = event.get("severity", "info")
            color = severity_colors.get(severity, "#bdc3c7")
            desc = html.escape(event.get("description", ""))
            event_type = html.escape(event.get("event_type", ""))

            rows_html += f"""
            <tr>
                <td class="time-cell">{ts}</td>
                <td><span class="severity-badge" style="background-color: {color};">{html.escape(severity)}</span></td>
                <td class="type-cell">{event_type}</td>
                <td>{desc}</td>
            </tr>"""

        return f"""
        <section class="section">
            <h2>Event Log</h2>
            <div class="table-container">
                <table>
                    <thead>
                        <tr>
                            <th>Time</th>
                            <th>Severity</th>
                            <th>Type</th>
                            <th>Description</th>
                        </tr>
                    </thead>
                    <tbody>{rows_html}</tbody>
                </table>
            </div>
        </section>"""

    def _build_heatmap_section(self, signal_data: List[Dict[str, Any]]) -> str:
        """Build signal heatmap section.

        Args:
            signal_data: Signal data.

        Returns:
            HTML section string.
        """
        # Group by BSSID and time buckets
        devices: Dict[str, List[Dict[str, Any]]] = {}
        for sample in signal_data:
            bssid = sample.get("bssid", "unknown")
            if bssid not in devices:
                devices[bssid] = []
            devices[bssid].append(sample)

        heatmap_cells = ""
        for bssid, samples in list(devices.items())[:8]:
            ssid = samples[0].get("ssid", bssid) if samples else bssid
            avg_rssi = sum(s.get("rssi", -100) for s in samples) / len(samples) if samples else -100
            quality = rssi_to_quality(int(avg_rssi))

            # Color based on signal quality
            if quality >= 70:
                bg_color = "#27ae60"
            elif quality >= 40:
                bg_color = "#f39c12"
            else:
                bg_color = "#e74c3c"

            heatmap_cells += f"""
            <div class="heatmap-cell" style="background-color: {bg_color};">
                <div class="cell-ssid">{html.escape(ssid[:12])}</div>
                <div class="cell-rssi">{avg_rssi:.0f} dBm</div>
                <div class="cell-quality">{quality}%</div>
            </div>"""

        return f"""
        <section class="section">
            <h2>Signal Heatmap</h2>
            <div class="heatmap-grid">{heatmap_cells}</div>
            <div class="heatmap-legend">
                <span class="legend-item"><span class="legend-color" style="background: #27ae60;"></span> Strong (>=70%)</span>
                <span class="legend-item"><span class="legend-color" style="background: #f39c12;"></span> Medium (40-70%)</span>
                <span class="legend-item"><span class="legend-color" style="background: #e74c3c;"></span> Weak (<40%)</span>
            </div>
        </section>"""

    @staticmethod
    def _get_css() -> str:
        """Get inline CSS styles.

        Returns:
            CSS string.
        """
        return """
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body {
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            background: #f5f6fa;
            color: #2c3e50;
            line-height: 1.6;
        }
        .container { max-width: 1200px; margin: 0 auto; padding: 20px; }
        header {
            background: linear-gradient(135deg, #2c3e50, #3498db);
            color: white;
            padding: 30px;
            border-radius: 10px;
            margin-bottom: 20px;
        }
        header h1 { font-size: 28px; margin-bottom: 5px; }
        header .subtitle { opacity: 0.8; font-size: 14px; }
        header .meta { opacity: 0.6; font-size: 12px; margin-top: 10px; }
        .section {
            background: white;
            border-radius: 10px;
            padding: 20px;
            margin-bottom: 20px;
            box-shadow: 0 2px 10px rgba(0,0,0,0.05);
        }
        .section h2 {
            font-size: 20px;
            margin-bottom: 15px;
            padding-bottom: 10px;
            border-bottom: 2px solid #ecf0f1;
            color: #2c3e50;
        }
        .stat-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
            gap: 15px;
        }
        .stat-card {
            background: linear-gradient(135deg, #667eea, #764ba2);
            color: white;
            padding: 20px;
            border-radius: 8px;
            text-align: center;
        }
        .stat-value { font-size: 28px; font-weight: bold; }
        .stat-label { font-size: 12px; opacity: 0.8; margin-top: 5px; }
        .charts-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(300px, 1fr));
            gap: 15px;
        }
        .chart-container {
            border: 1px solid #ecf0f1;
            border-radius: 8px;
            padding: 15px;
        }
        .chart-container h3 { font-size: 14px; margin-bottom: 10px; color: #7f8c8d; }
        .vital-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(250px, 1fr));
            gap: 15px;
        }
        .vital-card {
            text-align: center;
            padding: 20px;
            border: 1px solid #ecf0f1;
            border-radius: 8px;
        }
        .vital-value { font-size: 36px; font-weight: bold; color: #2c3e50; }
        .vital-unit { font-size: 14px; color: #95a5a6; }
        .disclaimer { font-size: 12px; color: #95a5a6; margin-top: 10px; font-style: italic; }
        .activity-chart { max-width: 600px; }
        .activity-bar {
            display: flex;
            align-items: center;
            margin-bottom: 8px;
        }
        .activity-label { width: 80px; font-size: 13px; font-weight: 500; }
        .bar-bg {
            flex: 1;
            height: 24px;
            background: #ecf0f1;
            border-radius: 12px;
            overflow: hidden;
        }
        .bar-fill {
            height: 100%;
            border-radius: 12px;
            transition: width 0.3s ease;
        }
        .activity-pct { width: 50px; text-align: right; font-size: 13px; }
        .table-container { overflow-x: auto; }
        table { width: 100%; border-collapse: collapse; font-size: 13px; }
        th {
            background: #f8f9fa;
            padding: 10px;
            text-align: left;
            font-weight: 600;
            border-bottom: 2px solid #dee2e6;
        }
        td { padding: 8px 10px; border-bottom: 1px solid #ecf0f1; }
        .time-cell { white-space: nowrap; color: #7f8c8d; font-size: 12px; }
        .type-cell { font-weight: 500; }
        .severity-badge {
            display: inline-block;
            padding: 2px 8px;
            border-radius: 10px;
            color: white;
            font-size: 11px;
            font-weight: 600;
        }
        .heatmap-grid {
            display: grid;
            grid-template-columns: repeat(auto-fill, minmax(120px, 1fr));
            gap: 10px;
        }
        .heatmap-cell {
            color: white;
            padding: 15px;
            border-radius: 8px;
            text-align: center;
            min-height: 80px;
            display: flex;
            flex-direction: column;
            justify-content: center;
        }
        .cell-ssid { font-size: 11px; font-weight: 600; margin-bottom: 4px; }
        .cell-rssi { font-size: 16px; font-weight: bold; }
        .cell-quality { font-size: 11px; opacity: 0.8; }
        .heatmap-legend {
            display: flex;
            gap: 20px;
            margin-top: 15px;
            font-size: 12px;
        }
        .legend-item { display: flex; align-items: center; gap: 5px; }
        .legend-color {
            display: inline-block;
            width: 12px;
            height: 12px;
            border-radius: 3px;
        }
        .no-data { color: #95a5a6; font-style: italic; }
        footer {
            text-align: center;
            padding: 20px;
            color: #95a5a6;
            font-size: 12px;
        }
        canvas { width: 100% !important; height: auto !important; }
        """

    @staticmethod
    def _get_js() -> str:
        """Get inline JavaScript for charts.

        Returns:
            JavaScript string.
        """
        return """
        function drawLineChart(canvasId, data, label, color) {
            var canvas = document.getElementById(canvasId);
            if (!canvas) return;
            var ctx = canvas.getContext('2d');
            var w = canvas.width;
            var h = canvas.height;
            var padding = 30;

            ctx.clearRect(0, 0, w, h);

            if (!data || data.length < 2) {
                ctx.fillStyle = '#95a5a6';
                ctx.font = '12px sans-serif';
                ctx.textAlign = 'center';
                ctx.fillText('Insufficient data', w/2, h/2);
                return;
            }

            var minVal = Math.min.apply(null, data);
            var maxVal = Math.max.apply(null, data);
            var range = maxVal - minVal || 1;

            // Grid lines
            ctx.strokeStyle = '#ecf0f1';
            ctx.lineWidth = 1;
            for (var i = 0; i <= 4; i++) {
                var y = padding + (h - 2*padding) * i / 4;
                ctx.beginPath();
                ctx.moveTo(padding, y);
                ctx.lineTo(w - padding, y);
                ctx.stroke();

                var val = maxVal - (range * i / 4);
                ctx.fillStyle = '#95a5a6';
                ctx.font = '10px sans-serif';
                ctx.textAlign = 'right';
                ctx.fillText(val.toFixed(0), padding - 5, y + 3);
            }

            // Line
            ctx.strokeStyle = color;
            ctx.lineWidth = 2;
            ctx.lineJoin = 'round';
            ctx.beginPath();
            for (var i = 0; i < data.length; i++) {
                var x = padding + (w - 2*padding) * i / (data.length - 1);
                var y = padding + (h - 2*padding) * (1 - (data[i] - minVal) / range);
                if (i === 0) ctx.moveTo(x, y);
                else ctx.lineTo(x, y);
            }
            ctx.stroke();

            // Fill area
            ctx.lineTo(padding + (w - 2*padding), h - padding);
            ctx.lineTo(padding, h - padding);
            ctx.closePath();
            ctx.fillStyle = color + '15';
            ctx.fill();

            // Label
            ctx.fillStyle = '#7f8c8d';
            ctx.font = '11px sans-serif';
            ctx.textAlign = 'center';
            ctx.fillText(label, w/2, h - 5);
        }
        """


# ============================================================================
# Report Generator (Main Interface)
# ============================================================================

class ReportGenerator:
    """Main report generator combining ASCII and HTML report capabilities."""

    def __init__(
        self,
        output_dir: str = "reports",
        report_title: str = "SenseWave Report",
        include_charts: bool = True,
        include_heatmap: bool = True,
    ):
        """Initialize report generator.

        Args:
            output_dir: Output directory for reports.
            report_title: Default report title.
            include_charts: Whether to include charts in HTML reports.
            include_heatmap: Whether to include heatmaps in HTML reports.
        """
        self.ascii_chart = ASCIIChart()
        self.timeline = ActivityTimeline()
        self.html_generator = HTMLReportGenerator(
            output_dir=output_dir,
            report_title=report_title,
            include_charts=include_charts,
            include_heatmap=include_heatmap,
        )
        self.output_dir = output_dir

    def generate_terminal_report(
        self,
        signal_data: Optional[List[Dict[str, Any]]] = None,
        events: Optional[List[Dict[str, Any]]] = None,
        vital_data: Optional[List[Dict[str, Any]]] = None,
        activity_data: Optional[List[Dict[str, Any]]] = None,
    ) -> str:
        """Generate a terminal (ASCII) report.

        Args:
            signal_data: Signal sample data.
            events: Event data.
            vital_data: Vital signs data.
            activity_data: Activity level data.

        Returns:
            ASCII report string.
        """
        lines = []
        lines.append(colored("=" * 60, Style.HEADER))
        lines.append(colored("  SenseWave Report", Style.HEADER))
        lines.append(colored(f"  Generated: {format_timestamp()}", Style.DIM))
        lines.append(colored("=" * 60, Style.HEADER))
        lines.append("")

        # Signal overview
        if signal_data:
            lines.append(colored("[Signal Overview]", Style.HEADER))
            devices: Dict[str, List[float]] = {}
            for s in signal_data:
                bssid = s.get("bssid", "unknown")
                if bssid not in devices:
                    devices[bssid] = []
                devices[bssid].append(s.get("rssi", -100))

            for bssid, rssi_list in list(devices.items())[:5]:
                avg = sum(rssi_list) / len(rssi_list)
                lines.append(f"  {bssid}: avg={avg:.1f} dBm, samples={len(rssi_list)}")

            # RSSI chart for first device
            if rssi_list:
                chart = self.ascii_chart.line_chart(
                    rssi_list[-60:], title="RSSI Trend (Recent)", y_label="dBm"
                )
                lines.append("")
                lines.append(chart)
            lines.append("")

        # Vital signs
        if vital_data:
            valid = [v for v in vital_data if v.get("is_valid", False)]
            if valid:
                lines.append(colored("[Vital Signs]", Style.HEADER))
                latest = valid[-1]
                resp = latest.get("respiratory_rate", "N/A")
                heart = latest.get("heart_rate", "N/A")
                lines.append(f"  Respiratory Rate: {resp} breaths/min")
                lines.append(f"  Heart Rate: {heart} bpm")
                lines.append("")

        # Activity timeline
        if activity_data:
            activities = [
                ActivityLevel(
                    level=a.get("level", "unknown"),
                    intensity=a.get("intensity", 0.0),
                    timestamp=a.get("timestamp", 0),
                )
                for a in activity_data
            ]
            lines.append(self.timeline.render(activities[-60:]))
            lines.append("")

        # Recent events
        if events:
            lines.append(colored("[Recent Events]", Style.HEADER))
            for event in events[-10:]:
                severity = event.get("severity", "info")
                ts = format_timestamp(event.get("timestamp", 0), "%H:%M:%S")
                desc = event.get("description", "")
                color = {
                    "info": Style.INFO,
                    "warning": Style.WARNING,
                    "error": Style.ERROR,
                }.get(severity, Style.DIM)
                lines.append(f"  {colored(f'[{ts}]', Color.DIM)} {colored(f'[{severity}]', color)} {desc}")
            lines.append("")

        lines.append(colored("=" * 60, Style.DIM))
        return "\n".join(lines)

    def generate_html_report(
        self,
        signal_data: Optional[List[Dict[str, Any]]] = None,
        events: Optional[List[Dict[str, Any]]] = None,
        vital_data: Optional[List[Dict[str, Any]]] = None,
        activity_data: Optional[List[Dict[str, Any]]] = None,
        stats: Optional[Dict[str, Any]] = None,
        report_type: str = "daily",
    ) -> Optional[str]:
        """Generate an HTML report file.

        Args:
            signal_data: Signal sample data.
            events: Event data.
            vital_data: Vital signs data.
            activity_data: Activity level data.
            stats: Summary statistics.
            report_type: Report type.

        Returns:
            Path to generated file or None.
        """
        return self.html_generator.generate_report(
            signal_data=signal_data,
            events=events,
            vital_data=vital_data,
            activity_data=activity_data,
            stats=stats,
            report_type=report_type,
        )

    def __repr__(self) -> str:
        return f"ReportGenerator(output_dir={self.output_dir})"
