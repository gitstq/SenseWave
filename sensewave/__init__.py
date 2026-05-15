"""
SenseWave - Lightweight WiFi Spatial Intelligence Sensing Engine
轻量级WiFi空间智能感知引擎

通过分析WiFi信号变化实现人体存在检测、活动追踪、生命体征估算。
无需摄像头，隐私优先。
"""

__version__ = "1.0.0"
__author__ = "SenseWave Team"
__description__ = "Lightweight WiFi Spatial Intelligence Sensing Engine"

from .config import ConfigManager
from .wifi_scanner import WiFiScanner
from .spatial_analyzer import SpatialAnalyzer
from .vital_estimator import VitalEstimator
from .event_detector import EventDetector, AlertRule
from .data_manager import DataManager
from .report_generator import ReportGenerator, ASCIIChart, ActivityTimeline
from .utils import (
    SignalSample,
    DeviceInfo,
    Location,
    ActivityLevel,
    VitalSigns,
    Event,
    SignalBuffer,
    MovingAverage,
    ExponentialSmoothing,
)

__all__ = [
    "ConfigManager",
    "WiFiScanner",
    "SpatialAnalyzer",
    "VitalEstimator",
    "EventDetector",
    "AlertRule",
    "DataManager",
    "ReportGenerator",
    "ASCIIChart",
    "ActivityTimeline",
    "SignalSample",
    "DeviceInfo",
    "Location",
    "ActivityLevel",
    "VitalSigns",
    "Event",
    "SignalBuffer",
    "MovingAverage",
    "ExponentialSmoothing",
]
