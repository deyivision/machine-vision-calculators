# Machine Vision Calculators

Offline Python calculators and a command-line tool for the first stage of sizing a machine vision setup: choosing a line-scan camera, estimating the focal length of a conventional lens, and checking the field of view of a telecentric lens. The package includes an OpenCV example that measures parts in millimetres using a checkerboard.

The calculations follow the interactive tools published by Deyi Vision, including its [line scan camera calculator](https://deyivision.com/tools/line-scan-camera-calculator/) and [lens focal length calculator](https://deyivision.com/tools/lens-focal-length-calculator/). The telecentric calculator uses the same formulas as that site's telecentric lens tool. This package is useful when the same calculations need to run offline, in a script, or across a range of operating conditions.

## Installation

Requires Python 3.10 or later. From a checkout of this repository:

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
python -m pip install -e .
```

The calculators use only the Python standard library. For the image example and tests:

```bash
python -m pip install -e ".[vision,dev]"
```

## Command line

All commands print JSON.

```bash
mvcalc line-scan --width-mm 600 --defect-mm 0.3 --pixels-per-defect 3 --speed-m-per-min 60

mvcalc focal-length --preset 5mp-3.45 --fov-width-mm 100 --working-distance-mm 300

mvcalc telecentric --horizontal-pixels 2448 --vertical-pixels 2048 --pixel-um 3.45 \
  --magnification 0.3 --target-fov-width-mm 40

mvcalc presets
```

Use `mvcalc <command> --help` for options. `python -m machine_vision_calculators` is equivalent to `mvcalc`. Invalid input produces an exit code of 2.

For area-scan calculations, a preset can be replaced by custom values for `--horizontal-pixels`, `--pixel-um`, and, for telecentric lenses, `--vertical-pixels`.

## Python API

```python
from machine_vision_calculators import line_scan

result = line_scan(width_mm=600, defect_mm=0.3, pixels_per_defect=3, speed_m_per_min=60)
print(result.sensor_pixels, result.line_rate_khz)
print(result.to_dict())
```

More examples:

```bash
python examples/basic_calculations.py
python examples/sweep.py > measurement-sweep.csv
```

The second example calculates line rates and line periods for several transport speeds.

## Formulas

Sensor dimensions are calculated from the active pixel count and pixel pitch:

```text
sensor width (mm) = horizontal pixels × pixel size (µm) / 1000
```

The same conversion gives sensor height from the vertical pixel count. Optical magnification is expressed as image size divided by object size, using its positive magnitude.

### Line-scan camera

Given the inspected width, the smallest defect, and the desired number of pixels across that defect:

```text
target object pixel size (mm) = smallest defect (mm) / pixels across defect
required pixels               = ceil(width (mm) × pixels across defect / smallest defect (mm))
selected sensor               = smallest of 1024, 2048, 4096, 8192, 16384 that is >= required pixels
actual object pixel size      = width / selected sensor pixels
line rate (lines/s)           = speed (m/min) × 1000 / 60 / actual object pixel size
line period (µs)              = 1,000,000 / line rate
```

The ceiling calculation subtracts 0.000000001 before rounding, matching the web calculator and avoiding an extra pixel caused by floating-point noise. If more than 16,384 pixels are needed, `sensor_pixels` is `null`, a warning is returned, and the remaining values use the required pixel count.

The line rate assumes square sampling: the distance travelled between successive lines equals the object pixel size across the sensor.

**Example.** A 600 mm web moving at 60 m/min, with a requirement to cover 0.3 mm defects with 3 pixels, needs 6,000 pixels. The next sensor size is 8,192 pixels, giving 0.07324 mm per pixel. At 1,000 mm/s, the required line rate is 13.65 kHz and each line period is 73.24 µs.

### Conventional lens focal length

```text
magnification m       = sensor width / field-of-view width
focal length (mm)     = working distance × m / (1 + m)
```

This comes from the thin-lens equation, `1 / f = 1 / do + 1 / di`, with `di = m × do`. Here the working distance is the distance from the object to the ideal thin lens.

The tool returns two candidates from 4, 6, 8, 12, 16, 25, 35, 50, 75 and 100 mm: the largest focal length less than or equal to the calculated value, and the smallest one greater than it. For each candidate at the same working distance:

```text
field-of-view width = sensor width × (working distance − focal length) / focal length
```

The field of view is `null` if the working distance is not greater than the candidate focal length. A candidate is also `null` when the calculated value falls outside the standard list on that side.

**Example.** A 2,448-pixel sensor with 3.45 µm pixels is 8.4456 mm wide. Covering 100 mm at 300 mm requires approximately 23.36 mm. At the same distance, a 16 mm lens covers about 149.9 mm and a 25 mm lens covers about 92.9 mm. The longer lens does not meet the requested width, so preserving the full field requires the shorter lens or a change in working distance.

### Telecentric lens field of view

```text
field-of-view width   = sensor width / magnification
field-of-view height  = sensor height / magnification
object pixel size µm  = sensor pixel size µm / magnification
field diagonal        = sqrt(field-of-view width² + field-of-view height²)
target magnification  = sensor width / target field-of-view width
```

**Example.** With the same 2,448 × 2,048 sensor and a 0.3× lens, the field is approximately 28.15 × 23.55 mm. Each pixel covers 11.5 µm, and the diagonal is 36.70 mm. A 40 mm wide field needs a magnification of about 0.211×.

## Measuring parts with OpenCV

![Synthetic image with a checkerboard and three measured parts](docs/images/annotated.png)

The test image was generated by `examples/measure_objects.py`; it contains no photographs or third-party images.

```bash
python examples/measure_objects.py --output-dir measurement-output
```

This writes the synthetic input, an annotated image, and `measurements.json`. To process your own image:

```bash
python examples/measure_objects.py --image my-image.png --square-mm 5 \
  --inner-corners 7 5 --output-dir measurement-output
```

Put the checkerboard and the parts in the same plane, with the camera parallel to that plane. The parts must be dark, separated, and on a light background, and must not overlap the checkerboard or the half-square margin around it.

The example detects the inner checkerboard corners and takes the median distance between neighbouring corners. Millimetres per pixel equals the known square size divided by that distance. It then uses Otsu thresholding to segment the parts. For nearly rectangular parts, it fits lines to the four sides. Other parts use a minimum-area rectangle. Areas come from counting the pixels inside the outer contour, and the equivalent diameter is the diameter of a circle with the same area.

Synthetic scene results at 0.1 mm per pixel:

| Part | Known dimensions | Measured dimensions |
| --- | --- | --- |
| Plate rotated 25° | 22 × 12 mm | 22.024 × 12.020 mm |
| Disk | 14 mm diameter | 13.991 mm equivalent diameter |
| Axis-aligned plate | 16 × 8 mm | 16.001 × 8.000 mm |

## Validation and limitations

```bash
python -m pytest
```

`tests/website_reference.json` contains results produced by the website's original JavaScript calculations on 28 December 2026, including sensor boundaries and standard-lens edge cases. The Python tests compare against these stored results without needing network access.

These are selection estimates. Confirm real lenses against their datasheets: actual working distance is measured to the front of the lens, and the optical principal planes may differ from that reference. Check the image circle, minimum object distance, focus, depth of field, and telecentric lens coverage. For line-scan cameras, allow time within each line period for camera-specific timing limits, and use an encoder when transport speed varies. For background on how these components fit together, see [the overview of machine vision system components](https://deyivision.com/resources/machine-vision-system-components/).

The Python API accepts any positive finite values consistent with the website's calculation functions, except that sensor pixel counts must be integers. It does not enforce the minimum values of the website's HTML input fields. Unlike the website, which silently ignores a non-positive optional target width, the Python API raises an error for that value; omit the argument or pass `None` to leave it unspecified.

The OpenCV example estimates a single planar scale. It does not calibrate intrinsic camera parameters or correct lens distortion. Correct distortion and perspective before measuring real parts, and verify accuracy with a reference part.

## License and contact

Released under the [MIT License](LICENSE). Issues and pull requests with reproducible calculations, bug reports, or additional tests are welcome.

Maintained by Deyi Vision. Contact: sales@deyivision.com.
