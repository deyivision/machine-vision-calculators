---
title: Machine Vision Calculators
description: Install and run offline Python calculators for sizing a machine vision camera and lens setup.
---

# Machine Vision Calculators

Machine Vision Calculators is an open-source Python package for the first stage of sizing a machine vision setup. It calculates the resolution and line rate needed for a line-scan camera, estimates the focal length of a conventional lens, and finds the field of view of a telecentric lens.

Use the package to run these calculations offline, call them from a script, or compare several operating conditions. For a single interactive calculation, Deyi Vision publishes an online [line scan camera calculator](https://deyivision.com/tools/line-scan-camera-calculator/).

## What the package calculates

| Calculator | Python function | Inputs | Main outputs |
| --- | --- | --- | --- |
| Line-scan camera | `line_scan` | Inspected width, smallest defect, pixels per defect, transport speed | Required pixels, selected sensor size, line rate, line period |
| Conventional lens | `focal_length` | Horizontal sensor pixels, pixel size, field-of-view width, working distance | Sensor width, magnification, focal length, neighboring standard lenses |
| Telecentric lens | `telecentric_fov` | Horizontal and vertical sensor pixels, pixel size, magnification, optional target width | Field width, height and diagonal, object pixel size, target magnification |

See [Formulas](formulas.md) for the equations and worked examples, and [Usage and measurement](usage.md) for command-line options and the OpenCV measurement example.

## Installation

The package requires Python 3.10 or later. Download or clone the [source repository](https://github.com/deyivision/machine-vision-calculators), then run these commands from the repository directory:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -e .
```

On Windows, activate the environment with `.venv\Scripts\activate`. The calculators use only the Python standard library.

## Quick example

```python
from machine_vision_calculators import line_scan

result = line_scan(
    width_mm=600,
    defect_mm=0.3,
    pixels_per_defect=3,
    speed_m_per_min=60,
)
print(result.sensor_pixels, result.line_rate_khz)
print(result.to_dict())
```

This returns a selected sensor size of 8,192 pixels and a line rate of approximately 13.65 kHz. All calculator functions use keyword-only arguments. Every result has a `to_dict()` method.

## Before choosing hardware

The results are first-order estimates. Confirm a lens against its datasheet, including its image circle, focus range and depth of field. For a line-scan camera, check the camera's timing requirements and use an encoder if the transport speed varies.

## License and contact

The project is released under the [MIT License](https://github.com/deyivision/machine-vision-calculators/blob/main/LICENSE). Maintained by Deyi Vision. Contact: [sales@deyivision.com](mailto:sales@deyivision.com).
