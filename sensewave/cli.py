"""
SenseWave - CLI Entry Module
CLI入口模块 - 提供丰富的子命令体系，包括扫描、监控、检测、
生命体征估算、报告生成、校准、指纹管理、告警管理和数据导出。
"""

import argparse
import json
import logging
import os
import sys
import time
from typing import Any, Dict, List, Optional

from .config import ConfigManager
from .data_manager import DataManager
from .event_detector import AlertRule, EventDetector
from .report_generator import ReportGenerator
from .spatial_analyzer import SpatialAnalyzer
from .tui_dashboard import create_dashboard
from .utils import (
    Event,
    SignalSample,
    VitalSigns,
    colored,
    format_duration,
    format_timestamp,
    print_error,
    print_header,
    print_info,
    print_success,
    print_table,
    print_warning,
    setup_logger,
    Style,
)
from .vital_estimator import VitalEstimator
from .wifi_scanner import WiFiScanner

logger = setup_logger("sensewave")


# ============================================================================
# CLI Application
# ============================================================================

class SenseWaveCLI:
    """SenseWave command-line interface application."""

    def __init__(self):
        """Initialize CLI application."""
        self._config: Optional[ConfigManager] = None
        self._scanner: Optional[WiFiScanner] = None
        self._analyzer: Optional[SpatialAnalyzer] = None
        self._vital_estimator: Optional[VitalEstimator] = None
        self._event_detector: Optional[EventDetector] = None
        self._data_manager: Optional[DataManager] = None
        self._report_generator: Optional[ReportGenerator] = None
        self._start_time: float = time.time()

    def _load_config(self, config_path: Optional[str] = None) -> ConfigManager:
        """Load or create configuration.

        Args:
            config_path: Optional config file path.

        Returns:
            ConfigManager instance.
        """
        if self._config is None:
            self._config = ConfigManager(config_path)
            self._config.load()
            # Ensure data directory exists
            os.makedirs(self._config.get_data_dir(), exist_ok=True)
        return self._config

    def _get_scanner(self, config: ConfigManager) -> WiFiScanner:
        """Get or create WiFi scanner.

        Args:
            config: Configuration manager.

        Returns:
            WiFiScanner instance.
        """
        if self._scanner is None:
            sc = config.scanner
            self._scanner = WiFiScanner(
                scan_interval=sc.scan_interval,
                scan_timeout=sc.scan_timeout,
                smoothing_window=sc.smoothing_window,
                smoothing_alpha=sc.smoothing_alpha,
                interface=sc.interface,
                simulated_mode=sc.simulated_mode,
                simulated_devices=sc.simulated_devices,
                min_rssi=sc.min_rssi,
                max_rssi=sc.max_rssi,
            )
        return self._scanner

    def _get_analyzer(self, config: ConfigManager) -> SpatialAnalyzer:
        """Get or create spatial analyzer.

        Args:
            config: Configuration manager.

        Returns:
            SpatialAnalyzer instance.
        """
        if self._analyzer is None:
            ac = config.analyzer
            self._analyzer = SpatialAnalyzer(
                presence_threshold=ac.presence_threshold,
                activity_window=ac.activity_window,
                activity_threshold_light=ac.activity_threshold_light,
                activity_threshold_moderate=ac.activity_threshold_moderate,
                activity_threshold_vigorous=ac.activity_threshold_vigorous,
                min_samples_for_detection=ac.min_samples_for_detection,
                baseline_samples=ac.baseline_samples,
                baseline_update_interval=ac.baseline_update_interval,
                fingerprint_min_samples=ac.fingerprint_min_samples,
                location_algorithm=ac.location_algorithm,
            )
        return self._analyzer

    def _get_vital_estimator(self, config: ConfigManager) -> VitalEstimator:
        """Get or create vital estimator.

        Args:
            config: Configuration manager.

        Returns:
            VitalEstimator instance.
        """
        if self._vital_estimator is None:
            vc = config.vital
            self._vital_estimator = VitalEstimator(
                enabled=vc.enabled,
                respiratory_rate_range=vc.respiratory_rate_range,
                heart_rate_range=vc.heart_rate_range,
                analysis_window=vc.analysis_window,
                min_samples=vc.min_samples,
                noise_threshold=vc.noise_threshold,
                update_interval=vc.update_interval,
            )
        return self._vital_estimator

    def _get_event_detector(self, config: ConfigManager) -> EventDetector:
        """Get or create event detector.

        Args:
            config: Configuration manager.

        Returns:
            EventDetector instance.
        """
        if self._event_detector is None:
            ec = config.event
            self._event_detector = EventDetector(
                enabled=ec.enabled,
                entry_exit_threshold=ec.entry_exit_threshold,
                stillness_timeout=ec.stillness_timeout,
                anomaly_time_start=ec.anomaly_time_start,
                anomaly_time_end=ec.anomaly_time_end,
                signal_drop_threshold=ec.signal_drop_threshold,
                device_missing_timeout=ec.device_missing_timeout,
                alert_cooldown=ec.alert_cooldown,
            )
        return self._event_detector

    def _get_data_manager(self, config: ConfigManager) -> DataManager:
        """Get or create data manager.

        Args:
            config: Configuration manager.

        Returns:
            DataManager instance.
        """
        if self._data_manager is None:
            self._data_manager = DataManager(
                db_path=config.get_db_path(),
                retention_days=config.data.retention_days,
                auto_cleanup=config.data.auto_cleanup,
            )
        return self._data_manager

    def _get_report_generator(self, config: ConfigManager) -> ReportGenerator:
        """Get or create report generator.

        Args:
            config: Configuration manager.

        Returns:
            ReportGenerator instance.
        """
        if self._report_generator is None:
            rc = config.report
            self._report_generator = ReportGenerator(
                output_dir=config.get_report_dir(),
                report_title=rc.report_title,
                include_charts=rc.include_charts,
                include_heatmap=rc.include_heatmap,
            )
        return self._report_generator

    # =========================================================================
    # Subcommands
    # =========================================================================

    def cmd_scan(self, args: argparse.Namespace) -> int:
        """Execute scan command.

        Args:
            args: Parsed command arguments.

        Returns:
            Exit code.
        """
        config = self._load_config(args.config)
        scanner = self._get_scanner(config)

        count = args.count if hasattr(args, 'count') else 1
        json_output = hasattr(args, 'json') and args.json

        print_header("WiFi Signal Scan")
        print_info(f"Scan method: {scanner.scan_method}")
        print_info(f"Simulated: {scanner.simulated_mode}")
        print()

        results_all = []
        for i in range(count):
            samples = scanner.scan_once()
            results_all.extend(samples)
            if count > 1:
                print_info(f"Scan {i + 1}/{count}: {len(samples)} devices found")

        if not results_all:
            print_warning("No devices found")
            return 0

        # Display results
        devices = scanner.get_devices()
        if json_output:
            data = [d.to_dict() for d in devices.values()]
            print(json.dumps(data, indent=2, ensure_ascii=False))
        else:
            headers = ["BSSID", "SSID", "RSSI", "Quality", "Channel", "Frequency"]
            rows = []
            for bssid, dev in devices.items():
                freq_str = f"{dev.frequency:.0f} MHz" if dev.frequency else "N/A"
                rows.append([
                    bssid,
                    dev.ssid[:20],
                    f"{dev.rssi:.1f} dBm",
                    f"{dev.signal_quality}%",
                    str(dev.channel or "N/A"),
                    freq_str,
                ])
            print_table(headers, rows)

        print()
        print_success(f"Total: {len(devices)} devices")

        # Store to database
        if hasattr(args, 'store') and args.store:
            dm = self._get_data_manager(config)
            dm.store_signal_samples(results_all)
            print_info(f"Stored {len(results_all)} samples to database")

        return 0

    def cmd_monitor(self, args: argparse.Namespace) -> int:
        """Execute monitor command - real-time monitoring.

        Args:
            args: Parsed command arguments.

        Returns:
            Exit code.
        """
        config = self._load_config(args.config)
        scanner = self._get_scanner(config)
        analyzer = self._get_analyzer(config)
        vital_est = self._get_vital_estimator(config)
        event_det = self._get_event_detector(config)
        dm = self._get_data_manager(config)

        duration = None
        if hasattr(args, 'duration') and args.duration:
            try:
                duration = float(args.duration)
            except ValueError:
                print_error(f"Invalid duration: {args.duration}")
                return 1

        print_header("Real-Time Monitoring")
        print_info(f"Duration: {'Continuous (Ctrl+C to stop)' if duration is None else format_duration(duration)}")
        print_info(f"Scan interval: {scanner.scan_interval}s")
        print_info(f"Simulated: {scanner.simulated_mode}")
        print()
        print_info("Starting continuous scan...")
        print()

        scanner.start_continuous()
        start_time = time.time()
        scan_count = 0

        def on_event(event: Event) -> None:
            """Handle detected events."""
            sev_color = {
                "info": Style.INFO,
                "warning": Style.WARNING,
                "error": Style.ERROR,
            }.get(event.severity, Style.DIM)
            print(f"  {colored(f'[{event.severity.upper()}]', sev_color)} "
                  f"{event.description[:70]}")
            dm.store_event(event)

        event_det.on_event(on_event)

        try:
            while True:
                if duration and (time.time() - start_time) >= duration:
                    break

                time.sleep(scanner.scan_interval)
                scan_count += 1

                # Analyze
                presence = analyzer.detect_presence(scanner.buffer)
                activity = analyzer.analyze_activity(scanner.buffer)
                vital = vital_est.estimate(scanner.buffer, activity)
                events = event_det.detect_events(scanner.buffer, activity, presence)

                # Store signal data
                samples = []
                for bssid in scanner.get_active_bssids():
                    latest = scanner.buffer.get_latest(bssid)
                    if latest:
                        samples.append(latest)
                if samples:
                    dm.store_signal_samples(samples)

                # Store vital signs
                if vital.is_valid:
                    dm.store_vital_signs(vital)

                # Print status line
                anyone = any(presence.values())
                p_str = colored("PRESENT", Style.OK) if anyone else colored("EMPTY", Style.DIM)
                a_str = activity.level.upper()
                v_str = ""
                if vital.is_valid and vital.respiratory_rate:
                    v_str = f" | Resp: {vital.respiratory_rate:.1f}"

                print(f"\r  [{scan_count}] {p_str} | Activity: {a_str} "
                      f"({activity.intensity:.2f}){v_str} | "
                      f"Devices: {scanner.device_count}   ", end="", flush=True)

        except KeyboardInterrupt:
            print()
            print_info("Monitoring stopped by user")
        finally:
            scanner.stop_continuous()

        print()
        print_success(f"Monitoring complete: {scan_count} scans")
        return 0

    def cmd_detect(self, args: argparse.Namespace) -> int:
        """Execute detect command - presence detection.

        Args:
            args: Parsed command arguments.

        Returns:
            Exit code.
        """
        config = self._load_config(args.config)
        scanner = self._get_scanner(config)
        analyzer = self._get_analyzer(config)

        print_header("Presence Detection")
        print_info("Performing initial scans for detection...")

        # Collect samples
        num_scans = 10
        for i in range(num_scans):
            scanner.scan_once()
            print_info(f"Scan {i + 1}/{num_scans}: {scanner.device_count} devices")

        if scanner.device_count == 0:
            print_warning("No devices detected")
            return 0

        print()
        print_info("Analyzing presence...")

        presence = analyzer.detect_presence(scanner.buffer)
        activity = analyzer.analyze_activity(scanner.buffer)

        print()
        print_header("Detection Results")

        for bssid, is_present in presence.items():
            dev = scanner.get_device(bssid)
            ssid = dev.ssid if dev else bssid
            status = colored("DETECTED", Style.OK) if is_present else colored("Not detected", Style.DIM)
            confidence = analyzer.get_presence_confidence(scanner.buffer, bssid)
            print(f"  {ssid[:20]:<20} {bssid}  {status} (confidence: {confidence:.2f})")

        print()
        anyone = any(presence.values())
        if anyone:
            print_success(f"Presence detected! Activity: {activity.level} (intensity: {activity.intensity:.2f})")
        else:
            print_info("No presence detected")

        return 0

    def cmd_vital(self, args: argparse.Namespace) -> int:
        """Execute vital command - vital signs estimation.

        Args:
            args: Parsed command arguments.

        Returns:
            Exit code.
        """
        config = self._load_config(args.config)
        scanner = self._get_scanner(config)
        vital_est = self._get_vital_estimator(config)
        analyzer = self._get_analyzer(config)

        print_header("Vital Signs Estimation")
        print_info("Collecting signal data for vital signs analysis...")

        # Collect samples over time
        num_scans = 30
        for i in range(num_scans):
            scanner.scan_once()
            if (i + 1) % 5 == 0:
                print_info(f"Scan {i + 1}/{num_scans}: {scanner.device_count} devices")
            time.sleep(max(0.5, scanner.scan_interval * 0.5))

        print()
        print_info("Estimating vital signs...")

        activity = analyzer.analyze_activity(scanner.buffer)
        vital = vital_est.estimate(scanner.buffer, activity)

        print()
        print_header("Vital Signs Results")

        if vital.is_valid:
            if vital.respiratory_rate is not None:
                print(f"  Respiratory Rate: {colored(f'{vital.respiratory_rate:.1f}', Style.OK)} breaths/min "
                      f"(confidence: {vital.respiratory_confidence:.2f})")
            if vital.heart_rate is not None:
                print(f"  Heart Rate:       {colored(f'{vital.heart_rate:.1f}', Style.OK)} bpm "
                      f"(confidence: {vital.heart_confidence:.2f})")
            print()
            print_info(f"Activity level: {activity.level} (may affect accuracy)")
            print_warning("Note: Vital signs are estimated from WiFi signals and may not be accurate")
        else:
            print_warning("Could not estimate vital signs (insufficient data or too much activity)")

        # Show trend if available
        history = vital_est.get_history()
        if history.count > 1:
            print()
            trend = history.get_trend_summary()
            print_info(f"Respiratory trend: {trend.get('respiratory_trend', 'unknown')}")
            print_info(f"Heart rate trend: {trend.get('heart_trend', 'unknown')}")

        return 0

    def cmd_report(self, args: argparse.Namespace) -> int:
        """Execute report command - generate reports.

        Args:
            args: Parsed command arguments.

        Returns:
            Exit code.
        """
        config = self._load_config(args.config)
        dm = self._get_data_manager(config)
        rg = self._get_report_generator(config)

        report_type = args.type if hasattr(args, 'type') else "daily"
        html_report = hasattr(args, 'html') and args.html

        print_header(f"Generate Report ({report_type})")

        # Get data from database
        since = time.time() - (86400 if report_type == "daily" else 86400 * 7)
        signal_data = [s.to_dict() for s in dm.get_signal_samples(since=since, limit=5000)]
        events = [e.to_dict() for e in dm.get_events(since=since, limit=500)]
        vital_data = [v.to_dict() for v in dm.get_vital_signs(since=since, limit=500)]
        stats = dm.get_database_stats()

        if html_report:
            print_info("Generating HTML report...")
            filepath = rg.generate_html_report(
                signal_data=signal_data,
                events=events,
                vital_data=vital_data,
                stats=stats,
                report_type=report_type,
            )
            if filepath:
                print_success(f"HTML report saved: {filepath}")
            else:
                print_error("Failed to generate HTML report")
                return 1
        else:
            print_info("Generating terminal report...")
            report = rg.generate_terminal_report(
                signal_data=signal_data,
                events=events,
                vital_data=vital_data,
            )
            print()
            print(report)

        return 0

    def cmd_calibrate(self, args: argparse.Namespace) -> int:
        """Execute calibrate command - environment calibration.

        Args:
            args: Parsed command arguments.

        Returns:
            Exit code.
        """
        config = self._load_config(args.config)
        scanner = self._get_scanner(config)
        analyzer = self._get_analyzer(config)

        print_header("Environment Baseline Calibration")
        print_warning("Please ensure the room is EMPTY during calibration")
        print()
        print_info("Starting calibration...")

        analyzer.start_calibration()
        num_scans = 50

        for i in range(num_scans):
            samples = scanner.scan_once()
            analyzer.add_calibration_samples(samples)
            if (i + 1) % 10 == 0:
                print_info(f"Calibration scan {i + 1}/{num_scans}")
            time.sleep(scanner.scan_interval)

        print()
        print_info("Computing baselines...")
        baselines = analyzer.finish_calibration()

        if baselines:
            print_success(f"Calibration complete: {len(baselines)} devices calibrated")
            print()
            for bssid, bl in baselines.items():
                print(f"  {bssid}: avg={bl.avg_rssi:.1f} dBm, "
                      f"stddev={bl.stddev_rssi:.2f}, samples={bl.sample_count}")
        else:
            print_warning("Calibration failed - insufficient data")

        return 0

    def cmd_fingerprint(self, args: argparse.Namespace) -> int:
        """Execute fingerprint command - signal fingerprint management.

        Args:
            args: Parsed command arguments.

        Returns:
            Exit code.
        """
        config = self._load_config(args.config)
        scanner = self._get_scanner(config)
        analyzer = self._get_analyzer(config)

        action = args.action if hasattr(args, 'action') else "list"

        if action == "list":
            fps = analyzer.list_fingerprints()
            if fps:
                print_header("Signal Fingerprints")
                headers = ["Name", "Location", "APs", "Samples", "Hash"]
                rows = []
                for fp in fps:
                    rows.append([
                        fp["name"],
                        f"({fp['location_x']:.1f}, {fp['location_y']:.1f})",
                        str(len(fp["signals"])),
                        str(fp["sample_count"]),
                        fp["hash"],
                    ])
                print_table(headers, rows)
            else:
                print_info("No fingerprints saved")

        elif action == "record":
            name = args.name if hasattr(args, 'name') else "default"
            loc_x = args.x if hasattr(args, 'x') else 0.0
            loc_y = args.y if hasattr(args, 'y') else 0.0

            print_header(f"Recording Fingerprint: {name}")
            print_info(f"Location: ({loc_x}, {loc_y})")
            print_info("Collecting signal samples...")

            analyzer.start_fingerprint_recording(name)
            num_scans = 20

            for i in range(num_scans):
                samples = scanner.scan_once()
                analyzer.add_fingerprint_samples(name, samples)
                if (i + 1) % 5 == 0:
                    print_info(f"Recording {i + 1}/{num_scans}")
                time.sleep(scanner.scan_interval)

            fp = analyzer.save_fingerprint(name, loc_x, loc_y)
            if fp:
                print_success(f"Fingerprint saved: {name} (hash: {fp.compute_hash()})")
            else:
                print_error("Failed to save fingerprint")

        elif action == "match":
            print_info("Scanning for fingerprint match...")
            samples = scanner.scan_once()
            result = analyzer.match_fingerprint(samples)
            if result:
                name, distance = result
                print_success(f"Match: {name} (distance: {distance:.2f})")
            else:
                print_info("No matching fingerprint found")

        elif action == "delete":
            name = args.name if hasattr(args, 'name') else ""
            if name and analyzer.delete_fingerprint(name):
                print_success(f"Fingerprint deleted: {name}")
            else:
                print_error(f"Fingerprint not found: {name}")

        elif action == "export":
            filepath = args.file if hasattr(args, 'file') else "fingerprints.json"
            if analyzer.save_fingerprints(filepath):
                print_success(f"Fingerprints exported: {filepath}")
            else:
                print_error("Export failed")

        elif action == "import":
            filepath = args.file if hasattr(args, 'file') else "fingerprints.json"
            if analyzer.load_fingerprints(filepath):
                print_success(f"Fingerprints imported: {filepath}")
            else:
                print_error("Import failed")

        return 0

    def cmd_alert(self, args: argparse.Namespace) -> int:
        """Execute alert command - alert rule management.

        Args:
            args: Parsed command arguments.

        Returns:
            Exit code.
        """
        config = self._load_config(args.config)
        detector = self._get_event_detector(config)

        action = args.action if hasattr(args, 'action') else "list"

        if action == "list":
            rules = detector.list_rules()
            if rules:
                print_header("Alert Rules")
                headers = ["Name", "Condition", "Threshold", "Severity", "Enabled", "Triggers"]
                rows = []
                for r in rules:
                    rows.append([
                        r["name"],
                        r["condition"],
                        str(r["threshold"]),
                        r["severity"],
                        "Yes" if r["enabled"] else "No",
                        str(r["trigger_count"]),
                    ])
                print_table(headers, rows)
            else:
                print_info("No alert rules configured")

        elif action == "add":
            name = args.name if hasattr(args, 'name') else "custom_rule"
            condition = args.condition if hasattr(args, 'condition') else "high_activity"
            threshold = args.threshold if hasattr(args, 'threshold') else 0.5
            severity = args.severity if hasattr(args, 'severity') else "warning"

            rule = AlertRule(
                name=name,
                condition=condition,
                threshold=threshold,
                severity=severity,
            )
            detector.add_rule(rule)
            print_success(f"Alert rule added: {name}")

        elif action == "remove":
            name = args.name if hasattr(args, 'name') else ""
            if detector.remove_rule(name):
                print_success(f"Alert rule removed: {name}")
            else:
                print_error(f"Rule not found: {name}")

        elif action == "enable":
            name = args.name if hasattr(args, 'name') else ""
            if detector.enable_rule(name):
                print_success(f"Rule enabled: {name}")
            else:
                print_error(f"Rule not found: {name}")

        elif action == "disable":
            name = args.name if hasattr(args, 'name') else ""
            if detector.disable_rule(name):
                print_success(f"Rule disabled: {name}")
            else:
                print_error(f"Rule not found: {name}")

        elif action == "history":
            events = detector.get_recent_events(limit=20)
            if events:
                print_header("Recent Events")
                headers = ["Time", "Severity", "Type", "Description"]
                rows = []
                for e in events:
                    rows.append([
                        format_timestamp(e.timestamp, "%H:%M:%S"),
                        e.severity,
                        e.event_type,
                        e.description[:50],
                    ])
                print_table(headers, rows)
            else:
                print_info("No events recorded")

        return 0

    def cmd_export(self, args: argparse.Namespace) -> int:
        """Execute export command - data export.

        Args:
            args: Parsed command arguments.

        Returns:
            Exit code.
        """
        config = self._load_config(args.config)
        dm = self._get_data_manager(config)

        data_type = args.type if hasattr(args, 'type') else "signals"
        fmt = args.format if hasattr(args, 'format') else "json"
        output = args.output if hasattr(args, 'output') else None

        if output is None:
            output = f"sensewave_{data_type}_export.{fmt}"

        print_header(f"Export Data ({data_type})")

        success = dm.export_to_file(output, data_type=data_type, format=fmt)
        if success:
            print_success(f"Data exported: {output}")
        else:
            print_error("Export failed")
            return 1

        return 0

    def cmd_dashboard(self, args: argparse.Namespace) -> int:
        """Execute dashboard command - TUI dashboard.

        Args:
            args: Parsed command arguments.

        Returns:
            Exit code.
        """
        config = self._load_config(args.config)
        scanner = self._get_scanner(config)
        analyzer = self._get_analyzer(config)
        vital_est = self._get_vital_estimator(config)
        event_det = self._get_event_detector(config)

        dc = config.dashboard

        def data_request() -> Dict[str, Any]:
            """Provide current data to the dashboard."""
            presence = analyzer.detect_presence(scanner.buffer)
            activity = analyzer.analyze_activity(scanner.buffer)
            vital = vital_est.estimate(scanner.buffer, activity)

            return {
                "devices": {bssid: dev.to_dict() for bssid, dev in scanner.get_devices().items()},
                "events": [e.to_dict() for e in event_det.get_recent_events(limit=50)],
                "vital": vital.to_dict(),
                "activity": {
                    "level": activity.level,
                    "intensity": activity.intensity,
                    "confidence": activity.confidence,
                },
                "presence": presence,
                "scan_method": scanner.scan_method or "unknown",
                "uptime": time.time() - self._start_time,
            }

        # Start scanning
        scanner.start_continuous()

        # Register scan callback for event detection
        def on_scan(samples: list) -> None:
            activity = analyzer.analyze_activity(scanner.buffer)
            presence = analyzer.detect_presence(scanner.buffer)
            event_det.detect_events(scanner.buffer, activity, presence)

        scanner.on_scan(on_scan)

        # Create and start dashboard
        dashboard = create_dashboard(
            refresh_interval=dc.refresh_interval,
            max_log_lines=dc.max_log_lines,
            on_data_request=data_request,
        )

        try:
            dashboard.start()
        except KeyboardInterrupt:
            pass
        finally:
            scanner.stop_continuous()
            dashboard.stop()

        return 0

    def cmd_config(self, args: argparse.Namespace) -> int:
        """Execute config command - configuration management.

        Args:
            args: Parsed command arguments.

        Returns:
            Exit code.
        """
        action = args.action if hasattr(args, 'action') else "show"
        config_path = args.config if hasattr(args, 'config') else None

        if action == "show":
            config = self._load_config(config_path)
            print_header("Current Configuration")
            print(json.dumps(config.config, indent=2, ensure_ascii=False))

        elif action == "generate":
            config = self._load_config(config_path)
            path = args.file if hasattr(args, 'file') else None
            if config.generate_default(path):
                print_success(f"Default configuration generated: {config.config_path}")
            else:
                print_error("Failed to generate configuration")
                return 1

        elif action == "validate":
            config = self._load_config(config_path)
            errors = config.validate()
            if errors:
                print_error("Configuration validation failed:")
                for err in errors:
                    print(f"  - {err}")
                return 1
            else:
                print_success("Configuration is valid")

        elif action == "set":
            config = self._load_config(config_path)
            key = args.key if hasattr(args, 'key') else ""
            value = args.value if hasattr(args, 'value') else ""
            if "." in key:
                section, k = key.split(".", 1)
                # Try to convert value
                try:
                    value = json.loads(value)
                except (json.JSONDecodeError, ValueError):
                    pass
                config.set(section, k, value)
                config.save()
                print_success(f"Set {key} = {value}")
            else:
                print_error("Key must be in format: section.key")

        return 0

    def cmd_version(self, args: argparse.Namespace) -> int:
        """Show version information.

        Args:
            args: Parsed arguments.

        Returns:
            Exit code.
        """
        print_header("SenseWave")
        print_info("Version: 1.0.0")
        print_info("Description: Lightweight WiFi Spatial Intelligence Sensing Engine")
        print_info("Python: " + sys.version.split()[0])
        return 0

    # =========================================================================
    # Argument Parser
    # =========================================================================

    def build_parser(self) -> argparse.ArgumentParser:
        """Build the argument parser with all subcommands.

        Returns:
            Configured ArgumentParser.
        """
        parser = argparse.ArgumentParser(
            prog="sensewave",
            description="SenseWave - Lightweight WiFi Spatial Intelligence Sensing Engine",
            formatter_class=argparse.RawDescriptionHelpFormatter,
            epilog="""
Examples:
  sensewave scan                    Scan WiFi signals
  sensewave scan -n 5 --json       Scan 5 times, JSON output
  sensewave monitor                 Start real-time monitoring
  sensewave monitor -d 300          Monitor for 5 minutes
  sensewave detect                  Run presence detection
  sensewave vital                   Estimate vital signs
  sensewave report --html           Generate HTML report
  sensewave calibrate               Calibrate environment baseline
  sensewave fingerprint record -n living_room -x 1.0 -y 2.0
  sensewave dashboard               Launch TUI dashboard
  sensewave config show             Show current configuration
            """,
        )

        parser.add_argument("-c", "--config", help="Path to configuration file")
        parser.add_argument("-v", "--version", action="store_true", help="Show version")

        subparsers = parser.add_subparsers(dest="command", help="Available commands")

        # scan
        scan_parser = subparsers.add_parser("scan", help="Scan WiFi signals")
        scan_parser.add_argument("-n", "--count", type=int, default=1, help="Number of scans")
        scan_parser.add_argument("--json", action="store_true", help="JSON output")
        scan_parser.add_argument("--store", action="store_true", help="Store to database")

        # monitor
        mon_parser = subparsers.add_parser("monitor", help="Real-time monitoring")
        mon_parser.add_argument("-d", "--duration", help="Duration in seconds")

        # detect
        subparsers.add_parser("detect", help="Human presence detection")

        # vital
        subparsers.add_parser("vital", help="Vital signs estimation")

        # report
        rep_parser = subparsers.add_parser("report", help="Generate reports")
        rep_parser.add_argument("-t", "--type", choices=["daily", "weekly", "custom"],
                                default="daily", help="Report type")
        rep_parser.add_argument("--html", action="store_true", help="Generate HTML report")

        # calibrate
        subparsers.add_parser("calibrate", help="Environment baseline calibration")

        # fingerprint
        fp_parser = subparsers.add_parser("fingerprint", help="Signal fingerprint management")
        fp_sub = fp_parser.add_subparsers(dest="action", help="Fingerprint action")
        fp_sub.add_parser("list", help="List fingerprints")
        fp_rec = fp_sub.add_parser("record", help="Record a fingerprint")
        fp_rec.add_argument("-n", "--name", required=True, help="Fingerprint name")
        fp_rec.add_argument("-x", type=float, default=0.0, help="Location X")
        fp_rec.add_argument("-y", type=float, default=0.0, help="Location Y")
        fp_match = fp_sub.add_parser("match", help="Match current signals")
        fp_del = fp_sub.add_parser("delete", help="Delete a fingerprint")
        fp_del.add_argument("-n", "--name", required=True, help="Fingerprint name")
        fp_exp = fp_sub.add_parser("export", help="Export fingerprints")
        fp_exp.add_argument("-f", "--file", default="fingerprints.json", help="Output file")
        fp_imp = fp_sub.add_parser("import", help="Import fingerprints")
        fp_imp.add_argument("-f", "--file", default="fingerprints.json", help="Input file")

        # alert
        alert_parser = subparsers.add_parser("alert", help="Alert rule management")
        alert_sub = alert_parser.add_subparsers(dest="action", help="Alert action")
        alert_sub.add_parser("list", help="List alert rules")
        alert_add = alert_sub.add_parser("add", help="Add alert rule")
        alert_add.add_argument("-n", "--name", required=True, help="Rule name")
        alert_add.add_argument("-c", "--condition", required=True,
                               choices=["rssi_drop", "high_activity", "device_missing",
                                        "low_rssi", "presence_change"],
                               help="Condition type")
        alert_add.add_argument("-t", "--threshold", type=float, default=0.5, help="Threshold")
        alert_add.add_argument("-s", "--severity", default="warning",
                               choices=["info", "warning", "error", "critical"],
                               help="Alert severity")
        alert_rm = alert_sub.add_parser("remove", help="Remove alert rule")
        alert_rm.add_argument("-n", "--name", required=True, help="Rule name")
        alert_en = alert_sub.add_parser("enable", help="Enable alert rule")
        alert_en.add_argument("-n", "--name", required=True, help="Rule name")
        alert_dis = alert_sub.add_parser("disable", help="Disable alert rule")
        alert_dis.add_argument("-n", "--name", required=True, help="Rule name")
        alert_sub.add_parser("history", help="Show event history")

        # export
        exp_parser = subparsers.add_parser("export", help="Export data")
        exp_parser.add_argument("-t", "--type", choices=["signals", "events", "vitals"],
                                default="signals", help="Data type")
        exp_parser.add_argument("-f", "--format", choices=["json", "csv"], default="json",
                                help="Export format")
        exp_parser.add_argument("-o", "--output", help="Output file path")

        # dashboard
        subparsers.add_parser("dashboard", help="Launch TUI dashboard")

        # config
        cfg_parser = subparsers.add_parser("config", help="Configuration management")
        cfg_sub = cfg_parser.add_subparsers(dest="action", help="Config action")
        cfg_sub.add_parser("show", help="Show configuration")
        cfg_gen = cfg_sub.add_parser("generate", help="Generate default config")
        cfg_gen.add_argument("-f", "--file", help="Output file path")
        cfg_sub.add_parser("validate", help="Validate configuration")
        cfg_set = cfg_sub.add_parser("set", help="Set configuration value")
        cfg_set.add_argument("key", help="Configuration key (section.key)")
        cfg_set.add_argument("value", help="Configuration value")

        return parser

    def run(self, argv: Optional[List[str]] = None) -> int:
        """Run the CLI application.

        Args:
            argv: Command-line arguments. Uses sys.argv if None.

        Returns:
            Exit code.
        """
        parser = self.build_parser()
        try:
            args = parser.parse_args(argv)
        except SystemExit as e:
            return e.code if isinstance(e.code, int) else 1

        if args.version:
            return self.cmd_version(args)

        if not args.command:
            parser.print_help()
            return 0

        # Map commands to methods
        cmd_map = {
            "scan": self.cmd_scan,
            "monitor": self.cmd_monitor,
            "detect": self.cmd_detect,
            "vital": self.cmd_vital,
            "report": self.cmd_report,
            "calibrate": self.cmd_calibrate,
            "fingerprint": self.cmd_fingerprint,
            "alert": self.cmd_alert,
            "export": self.cmd_export,
            "dashboard": self.cmd_dashboard,
            "config": self.cmd_config,
        }

        handler = cmd_map.get(args.command)
        if handler:
            try:
                return handler(args)
            except Exception as e:
                print_error(f"Error: {e}")
                logger.exception(f"Command '{args.command}' failed")
                return 1
        else:
            parser.print_help()
            return 0


def main(argv: Optional[List[str]] = None) -> int:
    """Main entry point for the CLI.

    Args:
        argv: Command-line arguments.

    Returns:
        Exit code.
    """
    cli = SenseWaveCLI()
    return cli.run(argv)
