# Formulas

Area-scan sensor dimensions are calculated from the active pixel count and pixel pitch:

```text
sensor width (mm) = horizontal pixels × pixel size (µm) / 1000
```

The same conversion gives sensor height when vertical pixels are used. Magnification is image size divided by object size and is entered as a positive value.

## Line-scan camera

The line-scan calculation starts with the width to inspect, the smallest defect to detect and the number of pixels that should cover that defect.

```text
target object pixel size (mm) = smallest defect (mm) / pixels across defect
required pixels               = ceil(width × pixels across defect / smallest defect − 0.000000001)
actual object pixel size      = width / selected sensor pixels
line rate (lines/s)           = speed (m/min) × 1000 / 60 / actual object pixel size
line period (µs)              = 1,000,000 / line rate
```

The function selects the smallest sensor among 1,024, 2,048, 4,096, 8,192 and 16,384 pixels that meets the required count. Subtracting a very small value before rounding prevents floating-point noise from adding an unnecessary pixel.

The line rate assumes square sampling: the material moves by one object pixel between successive lines.

For a 600 mm wide web moving at 60 m/min, covering 0.3 mm defects with 3 pixels requires 6,000 pixels. The selected 8,192-pixel sensor gives 0.07324 mm per pixel. The required line rate is 13.65 kHz, or 73.24 µs per line.

If more than 16,384 pixels are required, `sensor_pixels` is `None` in Python (`null` in JSON), and the result includes a warning. The remaining values are then calculated using the required pixel count.

## Conventional lens focal length

```text
magnification m  = sensor width / field-of-view width
focal length     = working distance × m / (1 + m)
```

This follows from the thin-lens equation, where the working distance is measured from the object to the ideal thin lens. A real lens datasheet usually measures working distance to the front of the lens, so compare the result with the manufacturer's data.

The function returns neighboring candidates from 4, 6, 8, 12, 16, 25, 35, 50, 75 and 100 mm. `lower` is the largest listed focal length less than or equal to the calculated value. `upper` is the smallest listed focal length greater than it. For each candidate:

```text
field-of-view width = sensor width × (working distance − focal length) / focal length
```

A candidate is empty when no listed lens exists on that side. Its field of view is empty when the working distance is not greater than that candidate's focal length.

A 2,448-pixel sensor with 3.45 µm pixels is 8.4456 mm wide. To cover 100 mm at a distance of 300 mm, the calculated focal length is approximately 23.36 mm. At the same distance, a 16 mm lens covers about 149.9 mm and a 25 mm lens covers about 92.9 mm. The 25 mm lens therefore does not cover the requested width. You can explore other sensor and distance combinations with the [online lens focal length calculator](https://deyivision.com/tools/lens-focal-length-calculator/).

## Telecentric lens field of view

```text
field-of-view width    = sensor width / magnification
field-of-view height   = sensor height / magnification
object pixel size (µm) = sensor pixel size (µm) / magnification
field diagonal         = sqrt(field-of-view width² + field-of-view height²)
target magnification   = sensor width / target field-of-view width
```

With a 2,448 × 2,048 sensor, 3.45 µm pixels and a 0.3× lens, the field is approximately 28.15 × 23.55 mm. Each pixel covers 11.5 µm and the field diagonal is 36.70 mm. Covering a 40 mm width would require a magnification of about 0.211×.

If no target width is supplied, `magnification_for_target` is empty. The corresponding browser-based tool is Deyi Vision's [telecentric lens FOV calculator](https://deyivision.com/tools/telecentric-lens-fov-calculator/). Check that the selected lens covers the sensor and provides the required field in practice.

## Input validation

Inputs must be positive, finite numbers. Sensor pixel counts must be whole numbers. Invalid values raise `ValueError` in Python. The package does not apply the separate minimum values used by the website's input fields.
