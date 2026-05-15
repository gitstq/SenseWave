"""
SenseWave - Configuration Management Module
配置管理模块 - 使用JSON格式配置文件，支持默认配置生成和配置验证。
"""

import json
import os
import copy
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

from .utils import setup_logger, get_platform, colored, Style

logger = setup_logger("sensewave.config")


# ============================================================================
# Default Configuration
# ============================================================================

DEFAULT_CONFIG: Dict[str, Any] = {
    "general": {
        "log_level": "INFO",
        "log_file": None,
        "data_dir": "~/.sensewave",
        "locale": "zh-CN",
    },
    "scanner": {
        "scan_interval": 2.0,
        "scan_timeout": 10.0,
        "min_rssi": -90,
        "max_rssi": -20,
        "smoothing_window": 5,
        "smoothing_alpha": 0.3,
        "simulated_mode": False,
        "simulated_devices": 5,
        "interface": None,
    },
    "analyzer": {
        "presence_threshold": 3.0,
        "activity_window": 30.0,
        "activity_threshold_light": 0.15,
        "activity_threshold_moderate": 0.35,
        "activity_threshold_vigorous": 0.60,
        "min_samples_for_detection": 10,
        "baseline_samples": 50,
        "baseline_update_interval": 300.0,
        "fingerprint_min_samples": 20,
        "location_algorithm": "weighted_centroid",
    },
    "vital": {
        "enabled": True,
        "respiratory_rate_range": [12, 25],
        "heart_rate_range": [50, 120],
        "analysis_window": 60.0,
        "min_samples": 30,
        "noise_threshold": 0.5,
        "update_interval": 5.0,
    },
    "event": {
        "enabled": True,
        "entry_exit_threshold": 5.0,
        "stillness_timeout": 1800.0,
        "anomaly_time_start": "00:00",
        "anomaly_time_end": "06:00",
        "signal_drop_threshold": 15.0,
        "device_missing_timeout": 300.0,
        "alert_cooldown": 60.0,
    },
    "data": {
        "database_file": "sensewave.db",
        "retention_days": 30,
        "auto_cleanup": True,
        "export_format": "json",
    },
    "report": {
        "output_dir": "reports",
        "html_template": "default",
        "include_charts": True,
        "include_heatmap": True,
        "report_title": "SenseWave Report",
    },
    "dashboard": {
        "refresh_interval": 1.0,
        "panel_layout": "default",
        "max_log_lines": 20,
        "color_scheme": "auto",
    },
    "alert_rules": {
        "rules": [],
    },
}


# ============================================================================
# Configuration Data Classes
# ============================================================================

@dataclass
class GeneralConfig:
    """General settings."""
    log_level: str = "INFO"
    log_file: Optional[str] = None
    data_dir: str = "~/.sensewave"
    locale: str = "zh-CN"


@dataclass
class ScannerConfig:
    """WiFi scanner settings."""
    scan_interval: float = 2.0
    scan_timeout: float = 10.0
    min_rssi: int = -90
    max_rssi: int = -20
    smoothing_window: int = 5
    smoothing_alpha: float = 0.3
    simulated_mode: bool = False
    simulated_devices: int = 5
    interface: Optional[str] = None


@dataclass
class AnalyzerConfig:
    """Spatial analyzer settings."""
    presence_threshold: float = 3.0
    activity_window: float = 30.0
    activity_threshold_light: float = 0.15
    activity_threshold_moderate: float = 0.35
    activity_threshold_vigorous: float = 0.60
    min_samples_for_detection: int = 10
    baseline_samples: int = 50
    baseline_update_interval: float = 300.0
    fingerprint_min_samples: int = 20
    location_algorithm: str = "weighted_centroid"


@dataclass
class VitalConfig:
    """Vital signs estimator settings."""
    enabled: bool = True
    respiratory_rate_range: List[float] = field(default_factory=lambda: [12, 25])
    heart_rate_range: List[float] = field(default_factory=lambda: [50, 120])
    analysis_window: float = 60.0
    min_samples: int = 30
    noise_threshold: float = 0.5
    update_interval: float = 5.0


@dataclass
class EventConfig:
    """Event detector settings."""
    enabled: bool = True
    entry_exit_threshold: float = 5.0
    stillness_timeout: float = 1800.0
    anomaly_time_start: str = "00:00"
    anomaly_time_end: str = "06:00"
    signal_drop_threshold: float = 15.0
    device_missing_timeout: float = 300.0
    alert_cooldown: float = 60.0


@dataclass
class DataConfig:
    """Data management settings."""
    database_file: str = "sensewave.db"
    retention_days: int = 30
    auto_cleanup: bool = True
    export_format: str = "json"


@dataclass
class ReportConfig:
    """Report generator settings."""
    output_dir: str = "reports"
    html_template: str = "default"
    include_charts: bool = True
    include_heatmap: bool = True
    report_title: str = "SenseWave Report"


@dataclass
class DashboardConfig:
    """TUI dashboard settings."""
    refresh_interval: float = 1.0
    panel_layout: str = "default"
    max_log_lines: int = 20
    color_scheme: str = "auto"


@dataclass
class AlertRule:
    """A custom alert rule definition."""
    name: str = ""
    condition: str = ""
    threshold: float = 0.0
    severity: str = "warning"
    enabled: bool = True
    cooldown: float = 60.0

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "AlertRule":
        """Create from dictionary."""
        return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})


@dataclass
class AlertRulesConfig:
    """Alert rules configuration."""
    rules: List[AlertRule] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {"rules": [r.to_dict() for r in self.rules]}

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "AlertRulesConfig":
        """Create from dictionary."""
        rules = [AlertRule.from_dict(r) for r in data.get("rules", [])]
        return cls(rules=rules)


# ============================================================================
# Configuration Manager
# ============================================================================

class ConfigManager:
    """Manages SenseWave configuration loading, saving, and validation."""

    def __init__(self, config_path: Optional[str] = None):
        """Initialize configuration manager.

        Args:
            config_path: Path to configuration file. If None, uses default path.
        """
        self._config_path = config_path or self._default_config_path()
        self._config: Dict[str, Any] = copy.deepcopy(DEFAULT_CONFIG)
        self._general: Optional[GeneralConfig] = None
        self._scanner: Optional[ScannerConfig] = None
        self._analyzer: Optional[AnalyzerConfig] = None
        self._vital: Optional[VitalConfig] = None
        self._event: Optional[EventConfig] = None
        self._data: Optional[DataConfig] = None
        self._report: Optional[ReportConfig] = None
        self._dashboard: Optional[DashboardConfig] = None
        self._alert_rules: Optional[AlertRulesConfig] = None

    @staticmethod
    def _default_config_path() -> str:
        """Get the default configuration file path.

        Returns:
            Default config file path.
        """
        config_dir = os.path.expanduser("~/.sensewave")
        return os.path.join(config_dir, "config.json")

    @property
    def config_path(self) -> str:
        """Get the configuration file path."""
        return self._config_path

    @property
    def config(self) -> Dict[str, Any]:
        """Get the raw configuration dictionary."""
        return self._config

    def load(self) -> bool:
        """Load configuration from file.

        Returns:
            True if loaded successfully, False otherwise.
        """
        if not os.path.exists(self._config_path):
            logger.info(f"Config file not found at {self._config_path}, using defaults")
            return False

        try:
            with open(self._config_path, "r", encoding="utf-8") as f:
                user_config = json.load(f)
            self._merge_config(self._config, user_config)
            logger.info(f"Configuration loaded from {self._config_path}")
            return True
        except json.JSONDecodeError as e:
            logger.error(f"Invalid JSON in config file: {e}")
            return False
        except IOError as e:
            logger.error(f"Could not read config file: {e}")
            return False

    def save(self, path: Optional[str] = None) -> bool:
        """Save current configuration to file.

        Args:
            path: Optional file path. Uses default if None.

        Returns:
            True if saved successfully, False otherwise.
        """
        save_path = path or self._config_path
        try:
            os.makedirs(os.path.dirname(save_path), exist_ok=True)
            with open(save_path, "w", encoding="utf-8") as f:
                json.dump(self._config, f, indent=2, ensure_ascii=False)
            logger.info(f"Configuration saved to {save_path}")
            return True
        except (IOError, OSError) as e:
            logger.error(f"Could not save config file: {e}")
            return False

    def generate_default(self, path: Optional[str] = None) -> bool:
        """Generate a default configuration file.

        Args:
            path: Optional file path. Uses default if None.

        Returns:
            True if generated successfully, False otherwise.
        """
        save_path = path or self._config_path
        try:
            os.makedirs(os.path.dirname(save_path), exist_ok=True)
            with open(save_path, "w", encoding="utf-8") as f:
                json.dump(DEFAULT_CONFIG, f, indent=2, ensure_ascii=False)
            logger.info(f"Default configuration generated at {save_path}")
            return True
        except (IOError, OSError) as e:
            logger.error(f"Could not generate config file: {e}")
            return False

    def get(self, section: str, key: str, default: Any = None) -> Any:
        """Get a configuration value.

        Args:
            section: Configuration section name.
            key: Configuration key.
            default: Default value if not found.

        Returns:
            Configuration value.
        """
        return self._config.get(section, {}).get(key, default)

    def set(self, section: str, key: str, value: Any) -> None:
        """Set a configuration value.

        Args:
            section: Configuration section name.
            key: Configuration key.
            value: Value to set.
        """
        if section not in self._config:
            self._config[section] = {}
        self._config[section][key] = value
        self._invalidate_cache()

    def get_section(self, section: str) -> Dict[str, Any]:
        """Get an entire configuration section.

        Args:
            section: Section name.

        Returns:
            Section dictionary.
        """
        return self._config.get(section, {})

    def validate(self) -> List[str]:
        """Validate the current configuration.

        Returns:
            List of validation error messages. Empty if valid.
        """
        errors = []

        # General
        log_level = self.get("general", "log_level", "INFO")
        if log_level.upper() not in ("DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"):
            errors.append(f"Invalid log_level: {log_level}")

        # Scanner
        if self.get("scanner", "scan_interval", 2.0) < 0.1:
            errors.append("scan_interval must be >= 0.1")
        if self.get("scanner", "smoothing_window", 5) < 1:
            errors.append("smoothing_window must be >= 1")
        alpha = self.get("scanner", "smoothing_alpha", 0.3)
        if not 0.0 <= alpha <= 1.0:
            errors.append("smoothing_alpha must be between 0.0 and 1.0")

        # Analyzer
        if self.get("analyzer", "presence_threshold", 3.0) < 0:
            errors.append("presence_threshold must be >= 0")
        if self.get("analyzer", "min_samples_for_detection", 10) < 1:
            errors.append("min_samples_for_detection must be >= 1")

        # Vital
        if self.get("vital", "analysis_window", 60.0) < 1.0:
            errors.append("analysis_window must be >= 1.0")

        # Event
        if self.get("event", "stillness_timeout", 1800.0) < 0:
            errors.append("stillness_timeout must be >= 0")

        # Data
        if self.get("data", "retention_days", 30) < 1:
            errors.append("retention_days must be >= 1")

        # Dashboard
        if self.get("dashboard", "refresh_interval", 1.0) < 0.1:
            errors.append("refresh_interval must be >= 0.1")

        return errors

    def _merge_config(self, base: Dict[str, Any], override: Dict[str, Any]) -> None:
        """Recursively merge override config into base config.

        Args:
            base: Base configuration dictionary (modified in place).
            override: Override configuration dictionary.
        """
        for key, value in override.items():
            if key in base and isinstance(base[key], dict) and isinstance(value, dict):
                self._merge_config(base[key], value)
            else:
                base[key] = value

    def _invalidate_cache(self) -> None:
        """Invalidate cached dataclass configurations."""
        self._general = None
        self._scanner = None
        self._analyzer = None
        self._vital = None
        self._event = None
        self._data = None
        self._report = None
        self._dashboard = None
        self._alert_rules = None

    # Typed property accessors

    @property
    def general(self) -> GeneralConfig:
        """Get general configuration as dataclass."""
        if self._general is None:
            section = self.get_section("general")
            self._general = GeneralConfig(**{k: v for k, v in section.items()
                                              if k in GeneralConfig.__dataclass_fields__})
        return self._general

    @property
    def scanner(self) -> ScannerConfig:
        """Get scanner configuration as dataclass."""
        if self._scanner is None:
            section = self.get_section("scanner")
            self._scanner = ScannerConfig(**{k: v for k, v in section.items()
                                              if k in ScannerConfig.__dataclass_fields__})
        return self._scanner

    @property
    def analyzer(self) -> AnalyzerConfig:
        """Get analyzer configuration as dataclass."""
        if self._analyzer is None:
            section = self.get_section("analyzer")
            self._analyzer = AnalyzerConfig(**{k: v for k, v in section.items()
                                                if k in AnalyzerConfig.__dataclass_fields__})
        return self._analyzer

    @property
    def vital(self) -> VitalConfig:
        """Get vital signs configuration as dataclass."""
        if self._vital is None:
            section = self.get_section("vital")
            self._vital = VitalConfig(**{k: v for k, v in section.items()
                                          if k in VitalConfig.__dataclass_fields__})
        return self._vital

    @property
    def event(self) -> EventConfig:
        """Get event detector configuration as dataclass."""
        if self._event is None:
            section = self.get_section("event")
            self._event = EventConfig(**{k: v for k, v in section.items()
                                          if k in EventConfig.__dataclass_fields__})
        return self._event

    @property
    def data(self) -> DataConfig:
        """Get data management configuration as dataclass."""
        if self._data is None:
            section = self.get_section("data")
            self._data = DataConfig(**{k: v for k, v in section.items()
                                        if k in DataConfig.__dataclass_fields__})
        return self._data

    @property
    def report(self) -> ReportConfig:
        """Get report configuration as dataclass."""
        if self._report is None:
            section = self.get_section("report")
            self._report = ReportConfig(**{k: v for k, v in section.items()
                                            if k in ReportConfig.__dataclass_fields__})
        return self._report

    @property
    def dashboard(self) -> DashboardConfig:
        """Get dashboard configuration as dataclass."""
        if self._dashboard is None:
            section = self.get_section("dashboard")
            self._dashboard = DashboardConfig(**{k: v for k, v in section.items()
                                                  if k in DashboardConfig.__dataclass_fields__})
        return self._dashboard

    @property
    def alert_rules(self) -> AlertRulesConfig:
        """Get alert rules configuration as dataclass."""
        if self._alert_rules is None:
            section = self.get_section("alert_rules")
            self._alert_rules = AlertRulesConfig.from_dict(section)
        return self._alert_rules

    def get_data_dir(self) -> str:
        """Get the resolved data directory path.

        Returns:
            Absolute path to data directory.
        """
        data_dir = self.get("general", "data_dir", "~/.sensewave")
        return os.path.abspath(os.path.expanduser(data_dir))

    def get_db_path(self) -> str:
        """Get the database file path.

        Returns:
            Absolute path to SQLite database.
        """
        db_file = self.get("data", "database_file", "sensewave.db")
        return os.path.join(self.get_data_dir(), db_file)

    def get_report_dir(self) -> str:
        """Get the report output directory.

        Returns:
            Absolute path to report directory.
        """
        report_dir = self.get("report", "output_dir", "reports")
        return os.path.join(self.get_data_dir(), report_dir)

    def __repr__(self) -> str:
        return f"ConfigManager(path={self._config_path})"
