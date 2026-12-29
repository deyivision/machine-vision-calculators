#!/usr/bin/env python3
"""Write a CSV of line-scan requirements at several transport speeds."""

import csv
import sys

from machine_vision_calculators import line_scan


def main():
    fields = [
        "speed_m_per_min", "sensor_pixels", "actual_object_pixel_mm",
        "line_rate_khz", "line_period_us",
    ]
    writer = csv.DictWriter(sys.stdout, fieldnames=fields, lineterminator=chr(10))
    writer.writeheader()
    for speed in (10, 20, 40, 60, 80, 120):
        r = line_scan(width_mm=600, defect_mm=0.3, pixels_per_defect=3, speed_m_per_min=speed)
        writer.writerow({
            "speed_m_per_min": speed,
            "sensor_pixels": r.sensor_pixels or "",
            "actual_object_pixel_mm": f"{r.actual_object_pixel_mm:.6f}",
            "line_rate_khz": f"{r.line_rate_khz:.3f}",
            "line_period_us": f"{r.line_period_us:.3f}",
        })


if __name__ == "__main__":
    main()
