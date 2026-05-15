"""
SenseWave - Data Management Module
数据管理模块 - 使用SQLite存储信号历史、事件日志，支持数据导出和清理。
"""

import csv
import io
import json
import logging
import os
import sqlite3
import time
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple

from .utils import (
    Event,
    SignalSample,
    VitalSigns,
    setup_logger,
    format_timestamp,
)

logger = setup_logger("sensewave.data")


# ============================================================================
# Database Schema
# ============================================================================

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS signal_samples (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    bssid TEXT NOT NULL,
    ssid TEXT DEFAULT '',
    rssi REAL NOT NULL,
    frequency REAL,
    channel INTEGER,
    noise REAL,
    timestamp REAL NOT NULL,
    created_at TEXT DEFAULT (datetime('now', 'localtime'))
);

CREATE INDEX IF NOT EXISTS idx_signal_bssid ON signal_samples(bssid);
CREATE INDEX IF NOT EXISTS idx_signal_timestamp ON signal_samples(timestamp);
CREATE INDEX IF NOT EXISTS idx_signal_bssid_ts ON signal_samples(bssid, timestamp);

CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    event_type TEXT NOT NULL,
    description TEXT NOT NULL,
    severity TEXT DEFAULT 'info',
    device_bssid TEXT,
    metadata TEXT,
    timestamp REAL NOT NULL,
    created_at TEXT DEFAULT (datetime('now', 'localtime'))
);

CREATE INDEX IF NOT EXISTS idx_events_type ON events(event_type);
CREATE INDEX IF NOT EXISTS idx_events_timestamp ON events(timestamp);
CREATE INDEX IF NOT EXISTS idx_events_severity ON events(severity);

CREATE TABLE IF NOT EXISTS vital_signs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    respiratory_rate REAL,
    heart_rate REAL,
    respiratory_confidence REAL DEFAULT 0.0,
    heart_confidence REAL DEFAULT 0.0,
    is_valid INTEGER DEFAULT 0,
    timestamp REAL NOT NULL,
    created_at TEXT DEFAULT (datetime('now', 'localtime'))
);

CREATE INDEX IF NOT EXISTS idx_vital_timestamp ON vital_signs(timestamp);

CREATE TABLE IF NOT EXISTS fingerprints (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT UNIQUE NOT NULL,
    location_x REAL DEFAULT 0.0,
    location_y REAL DEFAULT 0.0,
    signals TEXT NOT NULL,
    sample_count INTEGER DEFAULT 0,
    created_at TEXT DEFAULT (datetime('now', 'localtime')),
    updated_at TEXT DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS baselines (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    bssid TEXT UNIQUE NOT NULL,
    avg_rssi REAL NOT NULL,
    stddev_rssi REAL DEFAULT 0.0,
    min_rssi REAL DEFAULT -100.0,
    max_rssi REAL DEFAULT -30.0,
    sample_count INTEGER DEFAULT 0,
    created_at TEXT DEFAULT (datetime('now', 'localtime')),
    updated_at TEXT DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS system_info (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    updated_at TEXT DEFAULT (datetime('now', 'localtime'))
);
"""


# ============================================================================
# Data Manager
# ============================================================================

class DataManager:
    """Manages data storage, retrieval, export, and cleanup using SQLite."""

    def __init__(
        self,
        db_path: str = "sensewave.db",
        retention_days: int = 30,
        auto_cleanup: bool = True,
    ):
        """Initialize data manager.

        Args:
            db_path: Path to SQLite database file.
            retention_days: Number of days to retain data.
            auto_cleanup: Whether to auto-cleanup old data on init.
        """
        self.db_path = db_path
        self.retention_days = retention_days
        self.auto_cleanup = auto_cleanup
        self._connection: Optional[sqlite3.Connection] = None

        self._init_db()

        if self.auto_cleanup:
            self.cleanup_old_data()

        logger.info(f"DataManager initialized (db={self.db_path})")

    def _init_db(self) -> None:
        """Initialize database connection and create tables."""
        # Ensure directory exists
        db_dir = os.path.dirname(self.db_path)
        if db_dir:
            os.makedirs(db_dir, exist_ok=True)

        self._connection = sqlite3.connect(self.db_path)
        self._connection.row_factory = sqlite3.Row
        self._connection.execute("PRAGMA journal_mode=WAL")
        self._connection.execute("PRAGMA synchronous=NORMAL")

        # Create tables
        self._connection.executescript(SCHEMA_SQL)
        self._connection.commit()

        # Store initialization info
        self._set_system_info("db_version", "1.0")
        self._set_system_info("initialized_at", format_timestamp())

    def _get_cursor(self) -> sqlite3.Cursor:
        """Get a database cursor.

        Returns:
            SQLite cursor.

        Raises:
            RuntimeError: If database is not connected.
        """
        if self._connection is None:
            raise RuntimeError("Database not connected")
        return self._connection.cursor()

    def _set_system_info(self, key: str, value: str) -> None:
        """Set a system info key-value pair.

        Args:
            key: Info key.
            value: Info value.
        """
        cursor = self._get_cursor()
        cursor.execute(
            "INSERT OR REPLACE INTO system_info (key, value, updated_at) VALUES (?, ?, datetime('now', 'localtime'))",
            (key, value),
        )
        self._connection.commit()

    # =========================================================================
    # Signal Sample Storage
    # =========================================================================

    def store_signal_sample(self, sample: SignalSample) -> int:
        """Store a single signal sample.

        Args:
            sample: SignalSample to store.

        Returns:
            Row ID of inserted record.
        """
        cursor = self._get_cursor()
        cursor.execute(
            """INSERT INTO signal_samples (bssid, ssid, rssi, frequency, channel, noise, timestamp)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (
                sample.bssid,
                sample.ssid,
                sample.rssi,
                sample.frequency,
                sample.channel,
                sample.noise,
                sample.timestamp,
            ),
        )
        self._connection.commit()
        return cursor.lastrowid

    def store_signal_samples(self, samples: List[SignalSample]) -> int:
        """Store multiple signal samples in a batch.

        Args:
            samples: List of SignalSample objects.

        Returns:
            Number of records inserted.
        """
        if not samples:
            return 0

        cursor = self._get_cursor()
        rows = [
            (
                s.bssid, s.ssid, s.rssi, s.frequency,
                s.channel, s.noise, s.timestamp,
            )
            for s in samples
        ]
        cursor.executemany(
            """INSERT INTO signal_samples (bssid, ssid, rssi, frequency, channel, noise, timestamp)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            rows,
        )
        self._connection.commit()
        return len(rows)

    def get_signal_samples(
        self,
        bssid: Optional[str] = None,
        since: Optional[float] = None,
        until: Optional[float] = None,
        limit: int = 1000,
    ) -> List[SignalSample]:
        """Retrieve signal samples from database.

        Args:
            bssid: Filter by BSSID.
            since: Start timestamp.
            until: End timestamp.
            limit: Maximum records.

        Returns:
            List of SignalSample objects.
        """
        cursor = self._get_cursor()
        query = "SELECT * FROM signal_samples WHERE 1=1"
        params: List[Any] = []

        if bssid:
            query += " AND bssid = ?"
            params.append(bssid)
        if since:
            query += " AND timestamp >= ?"
            params.append(since)
        if until:
            query += " AND timestamp <= ?"
            params.append(until)

        query += " ORDER BY timestamp DESC LIMIT ?"
        params.append(limit)

        cursor.execute(query, params)
        rows = cursor.fetchall()

        samples = []
        for row in rows:
            samples.append(SignalSample(
                bssid=row["bssid"],
                ssid=row["ssid"],
                rssi=row["rssi"],
                frequency=row["frequency"],
                channel=row["channel"],
                noise=row["noise"],
                timestamp=row["timestamp"],
            ))
        return samples

    def get_signal_stats(
        self, bssid: str, since: Optional[float] = None, until: Optional[float] = None
    ) -> Dict[str, Any]:
        """Get signal statistics for a device.

        Args:
            bssid: MAC address.
            since: Start timestamp.
            until: End timestamp.

        Returns:
            Dictionary with statistics.
        """
        cursor = self._get_cursor()
        query = """
            SELECT
                COUNT(*) as count,
                AVG(rssi) as avg_rssi,
                MIN(rssi) as min_rssi,
                MAX(rssi) as max_rssi,
                GROUP_CONCAT(DISTINCT ssid) as ssids
            FROM signal_samples
            WHERE bssid = ?
        """
        params: List[Any] = [bssid]

        if since:
            query += " AND timestamp >= ?"
            params.append(since)
        if until:
            query += " AND timestamp <= ?"
            params.append(until)

        cursor.execute(query, params)
        row = cursor.fetchone()

        if row and row["count"] > 0:
            return {
                "bssid": bssid,
                "count": row["count"],
                "avg_rssi": round(row["avg_rssi"], 2) if row["avg_rssi"] else None,
                "min_rssi": row["min_rssi"],
                "max_rssi": row["max_rssi"],
                "ssids": (row["ssids"] or "").split(","),
            }
        return {"bssid": bssid, "count": 0}

    # =========================================================================
    # Event Storage
    # =========================================================================

    def store_event(self, event: Event) -> int:
        """Store a single event.

        Args:
            event: Event to store.

        Returns:
            Row ID.
        """
        cursor = self._get_cursor()
        metadata_json = json.dumps(event.metadata) if event.metadata else None
        cursor.execute(
            """INSERT INTO events (event_type, description, severity, device_bssid, metadata, timestamp)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (
                event.event_type,
                event.description,
                event.severity,
                event.device_bssid,
                metadata_json,
                event.timestamp,
            ),
        )
        self._connection.commit()
        return cursor.lastrowid

    def store_events(self, events: List[Event]) -> int:
        """Store multiple events in a batch.

        Args:
            events: List of Event objects.

        Returns:
            Number of records inserted.
        """
        if not events:
            return 0

        cursor = self._get_cursor()
        rows = [
            (
                e.event_type, e.description, e.severity,
                e.device_bssid,
                json.dumps(e.metadata) if e.metadata else None,
                e.timestamp,
            )
            for e in events
        ]
        cursor.executemany(
            """INSERT INTO events (event_type, description, severity, device_bssid, metadata, timestamp)
               VALUES (?, ?, ?, ?, ?, ?)""",
            rows,
        )
        self._connection.commit()
        return len(rows)

    def get_events(
        self,
        event_type: Optional[str] = None,
        severity: Optional[str] = None,
        since: Optional[float] = None,
        until: Optional[float] = None,
        limit: int = 100,
    ) -> List[Event]:
        """Retrieve events from database.

        Args:
            event_type: Filter by type.
            severity: Filter by severity.
            since: Start timestamp.
            until: End timestamp.
            limit: Maximum records.

        Returns:
            List of Event objects.
        """
        cursor = self._get_cursor()
        query = "SELECT * FROM events WHERE 1=1"
        params: List[Any] = []

        if event_type:
            query += " AND event_type = ?"
            params.append(event_type)
        if severity:
            query += " AND severity = ?"
            params.append(severity)
        if since:
            query += " AND timestamp >= ?"
            params.append(since)
        if until:
            query += " AND timestamp <= ?"
            params.append(until)

        query += " ORDER BY timestamp DESC LIMIT ?"
        params.append(limit)

        cursor.execute(query, params)
        rows = cursor.fetchall()

        events = []
        for row in rows:
            metadata = {}
            if row["metadata"]:
                try:
                    metadata = json.loads(row["metadata"])
                except json.JSONDecodeError:
                    pass

            events.append(Event(
                event_type=row["event_type"],
                description=row["description"],
                severity=row["severity"],
                device_bssid=row["device_bssid"],
                metadata=metadata,
                timestamp=row["timestamp"],
            ))
        return events

    # =========================================================================
    # Vital Signs Storage
    # =========================================================================

    def store_vital_signs(self, vital: VitalSigns) -> int:
        """Store vital signs reading.

        Args:
            vital: VitalSigns to store.

        Returns:
            Row ID.
        """
        cursor = self._get_cursor()
        cursor.execute(
            """INSERT INTO vital_signs
               (respiratory_rate, heart_rate, respiratory_confidence, heart_confidence, is_valid, timestamp)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (
                vital.respiratory_rate,
                vital.heart_rate,
                vital.respiratory_confidence,
                vital.heart_confidence,
                int(vital.is_valid),
                vital.timestamp,
            ),
        )
        self._connection.commit()
        return cursor.lastrowid

    def get_vital_signs(
        self, since: Optional[float] = None, until: Optional[float] = None, limit: int = 100
    ) -> List[VitalSigns]:
        """Retrieve vital signs from database.

        Args:
            since: Start timestamp.
            until: End timestamp.
            limit: Maximum records.

        Returns:
            List of VitalSigns objects.
        """
        cursor = self._get_cursor()
        query = "SELECT * FROM vital_signs WHERE 1=1"
        params: List[Any] = []

        if since:
            query += " AND timestamp >= ?"
            params.append(since)
        if until:
            query += " AND timestamp <= ?"
            params.append(until)

        query += " ORDER BY timestamp DESC LIMIT ?"
        params.append(limit)

        cursor.execute(query, params)
        rows = cursor.fetchall()

        vitals = []
        for row in rows:
            vitals.append(VitalSigns(
                respiratory_rate=row["respiratory_rate"],
                heart_rate=row["heart_rate"],
                respiratory_confidence=row["respiratory_confidence"],
                heart_confidence=row["heart_confidence"],
                is_valid=bool(row["is_valid"]),
                timestamp=row["timestamp"],
            ))
        return vitals

    # =========================================================================
    # Data Export
    # =========================================================================

    def export_signal_data(
        self,
        format: str = "json",
        bssid: Optional[str] = None,
        since: Optional[float] = None,
        until: Optional[float] = None,
        limit: int = 10000,
    ) -> str:
        """Export signal data to JSON or CSV format.

        Args:
            format: Export format ('json' or 'csv').
            bssid: Filter by BSSID.
            since: Start timestamp.
            until: End timestamp.
            limit: Maximum records.

        Returns:
            Formatted string (JSON or CSV).
        """
        samples = self.get_signal_samples(bssid=bssid, since=since, until=until, limit=limit)

        if format == "csv":
            return self._samples_to_csv(samples)
        else:
            return self._samples_to_json(samples)

    def export_events(
        self,
        format: str = "json",
        event_type: Optional[str] = None,
        severity: Optional[str] = None,
        since: Optional[float] = None,
        until: Optional[float] = None,
        limit: int = 1000,
    ) -> str:
        """Export events to JSON or CSV format.

        Args:
            format: Export format ('json' or 'csv').
            event_type: Filter by type.
            severity: Filter by severity.
            since: Start timestamp.
            until: End timestamp.
            limit: Maximum records.

        Returns:
            Formatted string.
        """
        events = self.get_events(
            event_type=event_type, severity=severity,
            since=since, until=until, limit=limit,
        )

        if format == "csv":
            return self._events_to_csv(events)
        else:
            return self._events_to_json(events)

    def export_to_file(
        self,
        filepath: str,
        data_type: str = "signals",
        format: str = "json",
        **kwargs: Any,
    ) -> bool:
        """Export data to a file.

        Args:
            filepath: Output file path.
            data_type: Type of data ('signals', 'events', 'vitals').
            format: Export format ('json' or 'csv').
            **kwargs: Additional filter arguments.

        Returns:
            True if exported successfully.
        """
        try:
            os.makedirs(os.path.dirname(filepath) if os.path.dirname(filepath) else ".", exist_ok=True)

            if data_type == "signals":
                content = self.export_signal_data(format=format, **kwargs)
            elif data_type == "events":
                content = self.export_events(format=format, **kwargs)
            elif data_type == "vitals":
                vitals = self.get_vital_signs(**kwargs)
                if format == "csv":
                    content = self._vitals_to_csv(vitals)
                else:
                    content = json.dumps(
                        [v.to_dict() for v in vitals],
                        indent=2, ensure_ascii=False,
                    )
            else:
                logger.error(f"Unknown data type: {data_type}")
                return False

            with open(filepath, "w", encoding="utf-8") as f:
                f.write(content)

            logger.info(f"Exported {data_type} to {filepath}")
            return True
        except (IOError, OSError) as e:
            logger.error(f"Export failed: {e}")
            return False

    @staticmethod
    def _samples_to_json(samples: List[SignalSample]) -> str:
        """Convert samples to JSON string."""
        data = [s.to_dict() for s in samples]
        return json.dumps(data, indent=2, ensure_ascii=False)

    @staticmethod
    def _samples_to_csv(samples: List[SignalSample]) -> str:
        """Convert samples to CSV string."""
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(["bssid", "ssid", "rssi", "frequency", "channel", "noise", "timestamp"])
        for s in samples:
            writer.writerow([
                s.bssid, s.ssid, s.rssi, s.frequency,
                s.channel, s.noise, s.timestamp,
            ])
        return output.getvalue()

    @staticmethod
    def _events_to_json(events: List[Event]) -> str:
        """Convert events to JSON string."""
        data = [e.to_dict() for e in events]
        return json.dumps(data, indent=2, ensure_ascii=False)

    @staticmethod
    def _events_to_csv(events: List[Event]) -> str:
        """Convert events to CSV string."""
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(["event_type", "description", "severity", "device_bssid", "timestamp"])
        for e in events:
            writer.writerow([
                e.event_type, e.description, e.severity,
                e.device_bssid, e.timestamp,
            ])
        return output.getvalue()

    @staticmethod
    def _vitals_to_csv(vitals: List[VitalSigns]) -> str:
        """Convert vital signs to CSV string."""
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow([
            "respiratory_rate", "heart_rate",
            "respiratory_confidence", "heart_confidence",
            "is_valid", "timestamp",
        ])
        for v in vitals:
            writer.writerow([
                v.respiratory_rate, v.heart_rate,
                v.respiratory_confidence, v.heart_confidence,
                v.is_valid, v.timestamp,
            ])
        return output.getvalue()

    # =========================================================================
    # Data Cleanup
    # =========================================================================

    def cleanup_old_data(self, days: Optional[int] = None) -> Dict[str, int]:
        """Remove data older than retention period.

        Args:
            days: Number of days to retain. Uses configured value if None.

        Returns:
            Dictionary with deletion counts.
        """
        retention_days = days or self.retention_days
        cutoff = time.time() - (retention_days * 86400)

        cursor = self._get_cursor()
        counts = {}

        # Clean signal samples
        cursor.execute("SELECT COUNT(*) FROM signal_samples WHERE timestamp < ?", (cutoff,))
        counts["signal_samples"] = cursor.fetchone()[0]
        cursor.execute("DELETE FROM signal_samples WHERE timestamp < ?", (cutoff,))

        # Clean events
        cursor.execute("SELECT COUNT(*) FROM events WHERE timestamp < ?", (cutoff,))
        counts["events"] = cursor.fetchone()[0]
        cursor.execute("DELETE FROM events WHERE timestamp < ?", (cutoff,))

        # Clean vital signs
        cursor.execute("SELECT COUNT(*) FROM vital_signs WHERE timestamp < ?", (cutoff,))
        counts["vital_signs"] = cursor.fetchone()[0]
        cursor.execute("DELETE FROM vital_signs WHERE timestamp < ?", (cutoff,))

        self._connection.commit()

        total = sum(counts.values())
        if total > 0:
            logger.info(f"Cleaned up {total} old records (retention: {retention_days} days)")

        return counts

    def get_database_stats(self) -> Dict[str, Any]:
        """Get database statistics.

        Returns:
            Dictionary with database statistics.
        """
        cursor = self._get_cursor()
        stats = {}

        # Table row counts
        for table in ["signal_samples", "events", "vital_signs", "fingerprints", "baselines"]:
            cursor.execute(f"SELECT COUNT(*) FROM {table}")
            stats[f"{table}_count"] = cursor.fetchone()[0]

        # Database file size
        try:
            stats["db_size_bytes"] = os.path.getsize(self.db_path)
            stats["db_size_mb"] = round(stats["db_size_bytes"] / (1024 * 1024), 2)
        except OSError:
            stats["db_size_bytes"] = 0
            stats["db_size_mb"] = 0.0

        # Date range
        cursor.execute("SELECT MIN(timestamp), MAX(timestamp) FROM signal_samples")
        row = cursor.fetchone()
        stats["earliest_sample"] = row[0]
        stats["latest_sample"] = row[1]

        # Unique devices
        cursor.execute("SELECT COUNT(DISTINCT bssid) FROM signal_samples")
        stats["unique_devices"] = cursor.fetchone()[0]

        return stats

    # =========================================================================
    # Connection Management
    # =========================================================================

    def close(self) -> None:
        """Close database connection."""
        if self._connection:
            self._connection.close()
            self._connection = None
            logger.info("Database connection closed")

    def __enter__(self) -> "DataManager":
        """Context manager entry."""
        return self

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        """Context manager exit."""
        self.close()

    def __repr__(self) -> str:
        return f"DataManager(db={self.db_path})"
