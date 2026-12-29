import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

cv2 = pytest.importorskip("cv2")
np = pytest.importorskip("numpy")

SCRIPT = Path(__file__).resolve().parents[1] / "examples" / "measure_objects.py"
spec = importlib.util.spec_from_file_location("measure_objects", SCRIPT)
measurement = importlib.util.module_from_spec(spec)
spec.loader.exec_module(measurement)


@pytest.fixture(scope="module")
def synthetic(tmp_path_factory):
    path = tmp_path_factory.mktemp("synthetic") / "image.png"
    measurement.generate_synthetic(path)
    return cv2.imread(str(path))


def assert_dimensions(result):
    rows = measurement.compare_synthetic(result)
    assert rows[0]["measured_mm"] == pytest.approx([22, 12], abs=0.15)
    assert rows[1]["measured_diameter_mm"] == pytest.approx(14, abs=0.15)
    assert rows[2]["measured_mm"] == pytest.approx([16, 8], abs=0.15)


def test_synthetic_dimensions(synthetic):
    result, annotated = measurement.measure(synthetic)
    assert result["calibration"]["mm_per_px"] == pytest.approx(0.1, abs=0.0002)
    assert annotated.shape == synthetic.shape
    assert_dimensions(result)


def test_scaled_synthetic_image(tmp_path):
    path = tmp_path / "scaled.png"
    measurement.generate_synthetic(path, scale=0.8)
    result, _ = measurement.measure(cv2.imread(str(path), cv2.IMREAD_GRAYSCALE))
    assert result["calibration"]["mm_per_px"] == pytest.approx(0.125, abs=0.0005)
    # Ground-truth helper expects default coordinates.
    lengths = sorted(o["length_mm"] for o in result["objects"])
    assert len(lengths) == 3
    assert result["objects"][0]["length_mm"] == pytest.approx(22, abs=0.2)


def test_reference_size_scales_physical_measurements(synthetic):
    first, _ = measurement.measure(synthetic, square_mm=5)
    second, _ = measurement.measure(synthetic, square_mm=10)
    assert second["objects"][0]["length_mm"] == pytest.approx(2 * first["objects"][0]["length_mm"], abs=0.002)
    assert second["objects"][0]["area_mm2"] == pytest.approx(4 * first["objects"][0]["area_mm2"], abs=0.01)


def test_missing_checkerboard():
    with pytest.raises(ValueError, match="checkerboard"):
        measurement.measure(np.full((300, 300), 235, dtype=np.uint8))


def test_border_object_is_skipped(synthetic):
    image = synthetic.copy()
    image[600:650, 0:60] = 25
    result, _ = measurement.measure(image)
    assert result["skipped_border_objects"] == 1
    assert len(result["objects"]) == 3


@pytest.mark.parametrize("bad", [0, -2, float("nan")])
def test_bad_square_size(synthetic, bad):
    with pytest.raises(ValueError):
        measurement.measure(synthetic, square_mm=bad)


def test_example_command(tmp_path, synthetic):
    source = tmp_path / "input.png"
    cv2.imwrite(str(source), synthetic)
    out = tmp_path / "out"
    subprocess.run(
        [sys.executable, str(SCRIPT), "--image", str(source), "--square-mm", "5", "--output-dir", str(out)],
        check=True, capture_output=True, text=True,
    )
    result = json.loads((out / "measurements.json").read_text())
    assert_dimensions(result)
    assert (out / "annotated.png").is_file()
