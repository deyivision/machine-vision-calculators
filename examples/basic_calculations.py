#!/usr/bin/env python3
"""Print the default worked examples used by the online calculators."""

import json

from machine_vision_calculators import focal_length, line_scan, telecentric_fov


def run():
    return {
        "line_scan": line_scan(
            width_mm=600, defect_mm=0.3, pixels_per_defect=3, speed_m_per_min=60
        ).to_dict(),
        "focal_length": focal_length(
            horizontal_pixels=2448, pixel_um=3.45, fov_width_mm=100, working_distance_mm=300
        ).to_dict(),
        "telecentric": telecentric_fov(
            horizontal_pixels=2448, vertical_pixels=2048, pixel_um=3.45,
            magnification=0.3, target_fov_width_mm=40,
        ).to_dict(),
    }


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
