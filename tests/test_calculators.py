import json
import math
import subprocess
import sys
from pathlib import Path

import pytest

from machine_vision_calculators import focal_length, line_scan, sensor_size_mm, telecentric_fov
from machine_vision_calculators.cli import main

REFERENCE = json.loads(Path(__file__).with_name("website_reference.json").read_text())


def lens(option):
    if option is None:
        return None
    return {"focalMm": option.focal_mm, "fovWidthMm": option.fov_width_mm}


@pytest.mark.parametrize("case", REFERENCE)
def test_matches_website_reference(case):
    args = case["input"]
    if case["kind"] == "line":
        r = line_scan(
            width_mm=args[0], defect_mm=args[1], pixels_per_defect=args[2], speed_m_per_min=args[3]
        )
        actual = {
            "objectPixelMm": r.object_pixel_mm,
            "requiredPixels": r.required_pixels,
            "sensorPixels": r.sensor_pixels,
            "actualObjectPixelMm": r.actual_object_pixel_mm,
            "lineRateKHz": r.line_rate_khz,
            "linePeriodUs": r.line_period_us,
        }
    elif case["kind"] == "focal":
        r = focal_length(
            horizontal_pixels=args[0], pixel_um=args[1], fov_width_mm=args[2], working_distance_mm=args[3]
        )
        actual = {
            "magnification": r.magnification,
            "focalMm": r.focal_mm,
            "lower": lens(r.lower),
            "upper": lens(r.upper),
        }
    else:
        r = telecentric_fov(
            horizontal_pixels=args[0],
            vertical_pixels=args[1],
            pixel_um=args[2],
            magnification=args[3],
            target_fov_width_mm=args[4],
        )
        actual = {
            "fovWidthMm": r.fov_width_mm,
            "fovHeightMm": r.fov_height_mm,
            "objectPixelUm": r.object_pixel_um,
            "fieldDiagonalMm": r.field_diagonal_mm,
            "magnificationForTarget": r.magnification_for_target,
        }
    def check(a, e):
        if isinstance(e, dict):
            assert isinstance(a, dict)
            assert a.keys() == e.keys()
            for key in e:
                check(a[key], e[key])
        elif isinstance(e, (int, float)):
            assert a == pytest.approx(e, rel=1e-10, abs=1e-10)
        else:
            assert a == e

    check(actual, case["expected"])


def test_published_line_scan_example():
    r = line_scan(width_mm=600, defect_mm=0.3, pixels_per_defect=3, speed_m_per_min=60)
    assert r.required_pixels == 6000
    assert r.sensor_pixels == 8192
    assert r.object_pixel_mm == pytest.approx(0.1)
    assert r.line_rate_khz == pytest.approx(13.6533333333)
    assert r.line_period_us == pytest.approx(73.2421875)
    assert r.warning is None


def test_line_scan_above_largest_sensor_uses_required_pixels():
    r = line_scan(width_mm=2000, defect_mm=0.3, pixels_per_defect=3, speed_m_per_min=60)
    assert r.sensor_pixels is None
    assert r.required_pixels == 20000
    assert r.actual_object_pixel_mm == pytest.approx(0.1)
    assert r.line_rate_khz == pytest.approx(10)
    assert r.warning


def test_thin_lens_equation():
    r = focal_length(horizontal_pixels=2448, pixel_um=3.45, fov_width_mm=100, working_distance_mm=300)
    image_distance = 300 * r.magnification
    assert 1 / r.focal_mm == pytest.approx(1 / 300 + 1 / image_distance)
    assert r.lower.focal_mm == 16
    assert r.upper.focal_mm == 25
    assert r.lower.fov_width_mm > 100 > r.upper.fov_width_mm


def test_exact_standard_focal_length_is_lower_candidate():
    r = focal_length(horizontal_pixels=1000, pixel_um=10, fov_width_mm=10, working_distance_mm=50)
    assert r.focal_mm == 25
    assert r.lower.focal_mm == 25
    assert r.upper.focal_mm == 35


def test_no_real_image_when_distance_is_too_short():
    r = focal_length(horizontal_pixels=1000, pixel_um=10, fov_width_mm=2, working_distance_mm=10)
    assert r.lower.focal_mm == 8
    assert r.upper.focal_mm == 12
    assert r.upper.fov_width_mm is None


def test_telecentric_target_round_trip():
    first = telecentric_fov(
        horizontal_pixels=2448, vertical_pixels=2048, pixel_um=3.45,
        magnification=0.3, target_fov_width_mm=40,
    )
    second = telecentric_fov(
        horizontal_pixels=2448, vertical_pixels=2048, pixel_um=3.45,
        magnification=first.magnification_for_target,
    )
    assert second.fov_width_mm == pytest.approx(40)
    assert second.magnification_for_target is None
    assert first.field_diagonal_mm == pytest.approx(math.hypot(first.fov_width_mm, first.fov_height_mm))


INVALID = [
    "width_mm", "defect_mm", "pixels_per_defect", "speed_m_per_min"
]


@pytest.mark.parametrize("bad", [0, -1, float("nan"), float("inf"), -float("inf"), True, "3", None])
def test_invalid_inputs(bad):
    for key in INVALID:
        args = dict(width_mm=600, defect_mm=0.3, pixels_per_defect=3, speed_m_per_min=60)
        args[key] = bad
        with pytest.raises(ValueError):
            line_scan(**args)
    for key in ["horizontal_pixels", "pixel_um", "fov_width_mm", "working_distance_mm"]:
        args = dict(horizontal_pixels=2448, pixel_um=3.45, fov_width_mm=100, working_distance_mm=300)
        args[key] = bad
        with pytest.raises(ValueError):
            focal_length(**args)
    for key in ["horizontal_pixels", "vertical_pixels", "pixel_um", "magnification", "target_fov_width_mm"]:
        if key == "target_fov_width_mm" and bad is None:
            continue
        args = dict(horizontal_pixels=2448, vertical_pixels=2048, pixel_um=3.45,
                    magnification=0.3, target_fov_width_mm=40)
        args[key] = bad
        with pytest.raises(ValueError):
            telecentric_fov(**args)


def test_fractional_pixel_count_rejected():
    with pytest.raises(ValueError):
        sensor_size_mm(100.5, 3.45)


def test_extreme_values_raise_value_error():
    with pytest.raises(ValueError):
        line_scan(width_mm=1e308, defect_mm=1e-308, pixels_per_defect=3, speed_m_per_min=1)
    with pytest.raises(ValueError):
        focal_length(horizontal_pixels=10**1000, pixel_um=3, fov_width_mm=10, working_distance_mm=10)
    with pytest.raises(ValueError):
        telecentric_fov(horizontal_pixels=100, vertical_pixels=100, pixel_um=3, magnification=1e-320)


def test_cli(capsys):
    assert main(["line-scan", "--width-mm", "600", "--defect-mm", ".3", "--speed-m-per-min", "60"]) == 0
    assert json.loads(capsys.readouterr().out)["sensor_pixels"] == 8192

    assert main(["focal-length", "--preset", "5mp-3.45", "--fov-width-mm", "100", "--working-distance-mm", "300"]) == 0
    preset = json.loads(capsys.readouterr().out)
    assert main(["focal-length", "--horizontal-pixels", "2448", "--pixel-um", "3.45",
                 "--fov-width-mm", "100", "--working-distance-mm", "300"]) == 0
    assert json.loads(capsys.readouterr().out) == preset

    assert main(["telecentric", "--preset", "5mp-3.45", "--magnification", ".3",
                 "--target-fov-width-mm", "40"]) == 0
    assert json.loads(capsys.readouterr().out)["object_pixel_um"] == pytest.approx(11.5)

    assert main(["presets"]) == 0
    assert len(json.loads(capsys.readouterr().out)) == 4


@pytest.mark.parametrize("args", [
    [],
    ["focal-length", "--fov-width-mm", "100", "--working-distance-mm", "300"],
    ["telecentric", "--preset", "5mp-3.45", "--pixel-um", "3", "--magnification", "1"],
    ["telecentric", "--preset", "5mp-3.45", "--magnification", "0"],
    ["line-scan", "--width-mm", "nan", "--defect-mm", "1", "--speed-m-per-min", "1"],
])
def test_cli_errors(args, capsys):
    try:
        code = main(args)
    except SystemExit as exc:
        code = exc.code
    assert code == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err


def test_module_entrypoint():
    p = subprocess.run(
        [sys.executable, "-m", "machine_vision_calculators", "presets"],
        capture_output=True, text=True, check=True,
    )
    assert "5mp-3.45" in json.loads(p.stdout)
