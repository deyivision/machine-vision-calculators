"""First-order optical calculations for machine vision selection."""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass
from numbers import Real

LINE_SCAN_SENSORS = (1024, 2048, 4096, 8192, 16384)
STANDARD_FOCAL_LENGTHS_MM = (4, 6, 8, 12, 16, 25, 35, 50, 75, 100)

# preset -> (horizontal pixels, vertical pixels, pixel size in micrometres)
SENSOR_PRESETS = {
    "1.6mp-3.45": (1440, 1080, 3.45),
    "5mp-3.45": (2448, 2048, 3.45),
    "12mp-3.45": (4096, 3000, 3.45),
    "24mp-2.74": (5328, 4608, 2.74),
}


class _Result:
    def to_dict(self) -> dict:
        return asdict(self)  # type: ignore[call-overload]


def _positive(name: str, value: float) -> float:
    if isinstance(value, bool) or not isinstance(value, Real):
        raise ValueError(f"{name} must be a positive finite number")
    try:
        number = float(value)
    except OverflowError as exc:
        raise ValueError(f"{name} must be a positive finite number") from exc
    if not math.isfinite(number) or number <= 0:
        raise ValueError(f"{name} must be a positive finite number")
    return number


def _pixels(name: str, value: int) -> float:
    number = _positive(name, value)
    if not number.is_integer():
        raise ValueError(f"{name} must be a whole number of pixels")
    return number


def _check_output(obj: object) -> None:
    """Reject numeric overflow rather than returning non-physical results."""
    def walk(value: object) -> None:
        if isinstance(value, dict):
            for item in value.values():
                walk(item)
        elif isinstance(value, float) and not math.isfinite(value):
            raise ValueError("inputs are outside the supported numeric range")

    walk(obj.to_dict())  # type: ignore[attr-defined]


def sensor_size_mm(pixels: int, pixel_um: float) -> float:
    """Convert a pixel count and pixel pitch to a physical sensor dimension."""
    result = _pixels("pixels", pixels) * _positive("pixel_um", pixel_um) / 1000
    return _positive("sensor size", result)


@dataclass(frozen=True)
class LineScanResult(_Result):
    object_pixel_mm: float
    required_pixels: int
    sensor_pixels: int | None
    actual_object_pixel_mm: float
    line_rate_khz: float
    line_period_us: float
    warning: str | None = None


@dataclass(frozen=True)
class LensOption(_Result):
    focal_mm: float
    fov_width_mm: float | None


@dataclass(frozen=True)
class FocalLengthResult(_Result):
    sensor_width_mm: float
    magnification: float
    focal_mm: float
    lower: LensOption | None
    upper: LensOption | None


@dataclass(frozen=True)
class TelecentricResult(_Result):
    sensor_width_mm: float
    sensor_height_mm: float
    fov_width_mm: float
    fov_height_mm: float
    object_pixel_um: float
    field_diagonal_mm: float
    magnification_for_target: float | None


def line_scan(
    *, width_mm: float, defect_mm: float, pixels_per_defect: float, speed_m_per_min: float
) -> LineScanResult:
    """Select a line-scan sensor and calculate line rate for square object sampling."""
    w = _positive("width_mm", width_mm)
    d = _positive("defect_mm", defect_mm)
    p = _positive("pixels_per_defect", pixels_per_defect)
    v = _positive("speed_m_per_min", speed_m_per_min)
    try:
        target = w * p / d
        if not math.isfinite(target):
            raise ValueError("inputs are outside the supported numeric range")
        required = math.ceil(target - 1e-9)
        if required <= 0:
            raise ValueError("required pixel count is outside the supported numeric range")
        sensor = next((s for s in LINE_SCAN_SENSORS if s >= required), None)
        actual = w / (sensor or required)
        rate = v * 1000 / 60 / actual
        result = LineScanResult(
            object_pixel_mm=d / p,
            required_pixels=required,
            sensor_pixels=sensor,
            actual_object_pixel_mm=actual,
            line_rate_khz=rate / 1000,
            line_period_us=1e6 / rate,
            warning=(
                None
                if sensor
                else "More than 16,384 pixels are needed: split the width across several cameras or relax the defect size."
            ),
        )
    except (OverflowError, ZeroDivisionError) as exc:
        raise ValueError("inputs are outside the supported numeric range") from exc
    _check_output(result)
    return result


def focal_length(
    *, horizontal_pixels: int, pixel_um: float, fov_width_mm: float, working_distance_mm: float
) -> FocalLengthResult:
    """Thin-lens focal length and neighbouring standard lens candidates."""
    s = sensor_size_mm(horizontal_pixels, pixel_um)
    fov = _positive("fov_width_mm", fov_width_mm)
    wd = _positive("working_distance_mm", working_distance_mm)
    m = s / fov
    if not math.isfinite(m) or m <= 0:
        raise ValueError("inputs are outside the supported numeric range")
    f = wd * (m / (1 + m))

    def option(c: int | None) -> LensOption | None:
        if c is None:
            return None
        return LensOption(float(c), s * (wd - c) / c if wd > c else None)

    lower = next((c for c in reversed(STANDARD_FOCAL_LENGTHS_MM) if c <= f), None)
    upper = next((c for c in STANDARD_FOCAL_LENGTHS_MM if c > f), None)
    result = FocalLengthResult(s, m, f, option(lower), option(upper))
    _check_output(result)
    return result


def telecentric_fov(
    *,
    horizontal_pixels: int,
    vertical_pixels: int,
    pixel_um: float,
    magnification: float,
    target_fov_width_mm: float | None = None,
) -> TelecentricResult:
    """Field of view and sampling for a fixed-magnification telecentric lens."""
    pixel = _positive("pixel_um", pixel_um)
    s = sensor_size_mm(horizontal_pixels, pixel)
    height = sensor_size_mm(vertical_pixels, pixel)
    m = _positive("magnification", magnification)
    target_m = None
    if target_fov_width_mm is not None:
        target_m = s / _positive("target_fov_width_mm", target_fov_width_mm)
    w, h = s / m, height / m
    result = TelecentricResult(
        sensor_width_mm=s,
        sensor_height_mm=height,
        fov_width_mm=w,
        fov_height_mm=h,
        object_pixel_um=pixel / m,
        field_diagonal_mm=math.hypot(w, h),
        magnification_for_target=target_m,
    )
    _check_output(result)
    return result
