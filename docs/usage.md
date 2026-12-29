# Usage and measurement

## Command line

The `mvcalc` command prints JSON. `python -m machine_vision_calculators` runs the same interface.

```bash
mvcalc line-scan --width-mm 600 --defect-mm 0.3 --pixels-per-defect 3 --speed-m-per-min 60

mvcalc focal-length --preset 5mp-3.45 --fov-width-mm 100 --working-distance-mm 300

mvcalc telecentric --horizontal-pixels 2448 --vertical-pixels 2048 --pixel-um 3.45 \
  --magnification 0.3 --target-fov-width-mm 40

mvcalc presets
```

Run `mvcalc <command> --help` to see the options for a command. Invalid input produces exit code 2. For line-scan calculations, `--pixels-per-defect` defaults to 3.

## Sensor presets

| Preset | Horizontal pixels | Vertical pixels | Pixel size (µm) |
| --- | ---: | ---: | ---: |
| `1.6mp-3.45` | 1,440 | 1,080 | 3.45 |
| `5mp-3.45` | 2,448 | 2,048 | 3.45 |
| `12mp-3.45` | 4,096 | 3,000 | 3.45 |
| `24mp-2.74` | 5,328 | 4,608 | 2.74 |

Use either a preset or custom sensor values. For custom values, provide `--horizontal-pixels` and `--pixel-um`; telecentric calculations also need `--vertical-pixels`.

## Scripted examples

Run the following from the repository directory:

```bash
python examples/basic_calculations.py
python examples/sweep.py > measurement-sweep.csv
```

The first example runs all three calculators. The second writes a CSV comparing line rates and line periods at transport speeds from 10 to 120 m/min.

## Measuring parts with OpenCV

Install the optional dependencies:

```bash
python -m pip install -e ".[vision,dev]"
```

Generate and measure a synthetic test image:

```bash
python examples/measure_objects.py --output-dir measurement-output
```

![Synthetic image with a checkerboard and three measured parts](images/annotated.png)

To measure your own image:

```bash
python examples/measure_objects.py --image my-image.png --square-mm 5 \
  --inner-corners 7 5 --output-dir measurement-output
```

Place the checkerboard and the parts in the same plane, parallel to the camera. Parts should be dark, separated and on a light background, without overlapping the checkerboard or its half-square margin.

The example divides the known checkerboard square size by the median distance in pixels between neighboring inner corners. It then segments the parts with Otsu thresholding and measures them using this scale.

This is a single planar scale estimate. The example does not correct lens distortion or perspective. Correct those effects before measuring real parts and verify the result against a reference part.

## Tests

```bash
python -m pytest
```

The tests compare calculation results with reference values stored in `tests/website_reference.json` and do not require network access.
