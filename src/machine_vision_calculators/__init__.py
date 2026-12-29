"""Offline machine vision selection calculators."""

from .core import (
    LINE_SCAN_SENSORS,
    SENSOR_PRESETS,
    STANDARD_FOCAL_LENGTHS_MM,
    focal_length,
    line_scan,
    sensor_size_mm,
    telecentric_fov,
)

__version__ = "0.1.0"
__all__ = [
    "LINE_SCAN_SENSORS",
    "SENSOR_PRESETS",
    "STANDARD_FOCAL_LENGTHS_MM",
    "focal_length",
    "line_scan",
    "sensor_size_mm",
    "telecentric_fov",
]
