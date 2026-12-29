#!/usr/bin/env python3
"""Measure separated dark objects using a checkerboard in the same image.

The included image is generated entirely from code. No camera is required.
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import cv2
import numpy as np

PATTERN = (7, 5)  # inner corners: columns, rows
SQUARE_MM = 5.0


def generate_synthetic(path: Path, scale: float = 1.0) -> None:
    """Draw a checkerboard and three dark parts at 10 px/mm by default."""
    if not math.isfinite(scale) or not 0.5 <= scale <= 1.5:
        raise ValueError("synthetic scale must be between 0.5 and 1.5")

    px = 10.0
    image = np.full((700, 1100), 235, dtype=np.uint8)
    square = int(SQUARE_MM * px)

    # 8 x 6 squares provide 7 x 5 inner corners.
    x0, y0 = 70, 160
    for row in range(PATTERN[1] + 1):
        for col in range(PATTERN[0] + 1):
            if (row + col) % 2 == 0:
                x, y = x0 + col * square, y0 + row * square
                image[y:y + square, x:x + square] = 25

    # A rotated 22 x 12 mm plate, a 14 mm disk and a 16 x 8 mm plate.
    yy, xx = np.mgrid[0:image.shape[0], 0:image.shape[1]]
    t = math.radians(25.0)
    u = (xx - 680.5) * math.cos(t) + (yy - 200.5) * math.sin(t)
    v = -(xx - 680.5) * math.sin(t) + (yy - 200.5) * math.cos(t)
    image[(np.abs(u) <= 110) & (np.abs(v) <= 60)] = 25
    cv2.circle(image, (650, 510), 70, 25, thickness=-1)
    image[400:480, 850:1010] = 25

    if scale != 1.0:
        image = cv2.resize(image, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    rng = np.random.default_rng(42)
    noisy = image.astype(np.float32) + rng.normal(0, 2.0, image.shape)
    image = np.clip(np.rint(noisy), 0, 255).astype(np.uint8)
    path.parent.mkdir(parents=True, exist_ok=True)
    if not cv2.imwrite(str(path), image):
        raise OSError(f"could not write {path}")


def find_board(gray: np.ndarray, pattern: tuple[int, int]) -> np.ndarray:
    flags = cv2.CALIB_CB_EXHAUSTIVE | cv2.CALIB_CB_ACCURACY
    found, corners = cv2.findChessboardCornersSB(gray, pattern, flags=flags)
    if not found or corners is None:
        raise ValueError(
            f"could not find a checkerboard with {pattern[0]} x {pattern[1]} inner corners"
        )
    return corners.reshape(pattern[1], pattern[0], 2).astype(np.float32)


def rectangle_dimensions(contour: np.ndarray) -> tuple:
    """Estimate rectangular dimensions from fitted sides.

    For shapes that are not close to rectangles, return the minimum-area
    rectangle expanded by one pixel on each axis.
    """
    rect = cv2.minAreaRect(contour)
    (cx, cy), (rw, rh), _ = rect
    fallback = ((cx, cy), (rw + 1.0, rh + 1.0), rect[2])
    if min(rw, rh) < 8 or cv2.contourArea(contour) / (rw * rh) < 0.94:
        return fallback

    corners = cv2.boxPoints(rect)
    points = contour.reshape(-1, 2).astype(np.float32)
    lines = []
    for i in range(4):
        p0, p1 = corners[i], corners[(i + 1) % 4]
        length = float(np.linalg.norm(p1 - p0))
        direction = (p1 - p0) / length
        normal = np.array([-direction[1], direction[0]])
        if np.dot((p0 + p1) / 2 - np.array([cx, cy]), normal) < 0:
            normal = -normal
        t = (points - p0) @ direction / length
        distance = np.abs((points - p0) @ normal)
        selected = points[(t > 0.1) & (t < 0.9) & (distance < 3.0)]
        if len(selected) < 8:
            return fallback
        vx, vy, lx, ly = cv2.fitLine(selected, cv2.DIST_HUBER, 0, 0.01, 0.01).ravel()
        n = np.array([-vy, vx], dtype=float)
        if np.dot(n, normal) < 0:
            n = -n
        # Account for the change from outer pixel centres to the edge.
        # Use half a pixel along the dominant axis.
        offset = 0.5 / max(abs(float(n[0])), abs(float(n[1])))
        point = np.array([lx, ly]) + n * offset
        lines.append((n, float(np.dot(n, point))))

    fitted = []
    for i in range(4):
        n0, d0 = lines[i]
        n1, d1 = lines[(i + 1) % 4]
        matrix = np.vstack([n0, n1])
        if abs(float(np.linalg.det(matrix))) < 0.5:
            return fallback
        fitted.append(np.linalg.solve(matrix, [d0, d1]))
    refined = cv2.minAreaRect(np.asarray(fitted, dtype=np.float32))
    if any(abs(a - b) > 5 for a, b in zip(sorted(refined[1]), sorted((rw, rh)))):
        return fallback
    return refined


def measure(
    image: np.ndarray,
    *,
    square_mm: float = SQUARE_MM,
    pattern: tuple[int, int] = PATTERN,
) -> tuple[dict, np.ndarray]:
    """Return measurements and an annotated BGR image.

    The detected checkerboard is masked out.
    Remaining dark, separated components are treated as parts.
    """
    if not math.isfinite(square_mm) or square_mm <= 0:
        raise ValueError("square size must be a positive finite number")
    if pattern[0] < 3 or pattern[1] < 3:
        raise ValueError("checkerboard needs at least 3 x 3 inner corners")
    if image is None or image.size == 0:
        raise ValueError("empty image")
    if image.dtype != np.uint8:
        raise ValueError("expected an 8-bit image")
    if image.ndim == 2:
        gray = image.copy()
    elif image.ndim == 3 and image.shape[2] == 3:
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    elif image.ndim == 3 and image.shape[2] == 4:
        gray = cv2.cvtColor(image, cv2.COLOR_BGRA2GRAY)
    else:
        raise ValueError("expected a grayscale, BGR or BGRA image")

    grid = find_board(gray, pattern)
    horizontal = np.linalg.norm(np.diff(grid, axis=1), axis=2)
    vertical = np.linalg.norm(np.diff(grid, axis=0), axis=2)
    distances = np.concatenate([horizontal.ravel(), vertical.ravel()])
    spacing = float(np.median(distances))
    mm_per_px = square_mm / spacing
    hv = float(np.median(horizontal))
    vv = float(np.median(vertical))
    anisotropy = abs(hv - vv) / max(hv, vv)
    if anisotropy > 0.03:
        raise ValueError(
            "checkerboard spacing differs between axes by more than 3%; "
            "correct perspective before using a single scale"
        )

    # Extend beyond the inner corners to enclose the board and a half-square margin.
    cols, rows = pattern
    ux = (grid[0, -1] - grid[0, 0]) / (cols - 1)
    uy = (grid[-1, 0] - grid[0, 0]) / (rows - 1)
    board = np.array(
        [
            grid[0, 0] - 1.5 * ux - 1.5 * uy,
            grid[0, -1] + 1.5 * ux - 1.5 * uy,
            grid[-1, -1] + 1.5 * ux + 1.5 * uy,
            grid[-1, 0] - 1.5 * ux + 1.5 * uy,
        ],
        dtype=np.float32,
    )

    blurred = cv2.GaussianBlur(gray, (3, 3), 0)
    threshold, mask = cv2.threshold(
        blurred, 0, 255, cv2.THRESH_BINARY_INV | cv2.THRESH_OTSU
    )
    cv2.fillConvexPoly(mask, np.round(board).astype(np.int32), 0)

    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    annotated = cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR)
    cv2.drawChessboardCorners(annotated, pattern, grid.reshape(-1, 1, 2), True)

    height, width = gray.shape
    min_area = (spacing * 0.25) ** 2
    objects = []
    skipped_border = 0
    for contour in sorted(contours, key=lambda c: (cv2.boundingRect(c)[1], cv2.boundingRect(c)[0])):
        if cv2.contourArea(contour) < min_area:
            continue
        x, y, w, h = cv2.boundingRect(contour)
        if x == 0 or y == 0 or x + w == width or y + h == height:
            skipped_border += 1
            continue

        # Rasterize the outer contour so holes do not change outer dimensions.
        single = np.zeros_like(mask)
        cv2.drawContours(single, [contour], -1, 255, thickness=cv2.FILLED)
        area_px = float(cv2.countNonZero(single))

        (cx, cy), (a, b), _ = rectangle_dimensions(contour)
        long_px, short_px = sorted((a, b), reverse=True)
        perimeter = cv2.arcLength(contour, True)
        circular = perimeter > 0 and 4 * math.pi * area_px / perimeter**2 > 0.9
        obj = {
            "id": len(objects) + 1,
            "center_px": [round(float(cx), 2), round(float(cy), 2)],
            "length_px": round(float(long_px), 2),
            "width_px": round(float(short_px), 2),
            "length_mm": round(float(long_px * mm_per_px), 3),
            "width_mm": round(float(short_px * mm_per_px), 3),
            "area_mm2": round(float(area_px * mm_per_px**2), 3),
            "equivalent_diameter_mm": round(float(2 * math.sqrt(area_px / math.pi) * mm_per_px), 3),
        }
        objects.append(obj)
        cv2.drawContours(annotated, [contour], -1, (30, 140, 30), 2)
        if circular:
            label = f'{obj["id"]}: diameter {obj["equivalent_diameter_mm"]:.2f} mm'
        else:
            label = f'{obj["id"]}: {obj["length_mm"]:.2f} x {obj["width_mm"]:.2f} mm'
        (tw, _), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 2)
        tx = max(5, min(x, width - tw - 5))
        ty = max(22, y - 12)
        cv2.putText(annotated, label, (tx, ty), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 190), 2)

    cv2.putText(
        annotated,
        f"Scale: {mm_per_px:.4f} mm/px",
        (30, 45),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.8,
        (150, 60, 0),
        2,
    )
    result = {
        "calibration": {
            "square_mm": square_mm,
            "inner_corners": list(pattern),
            "median_square_px": round(spacing, 4),
            "mm_per_px": mm_per_px,
        },
        "threshold": float(threshold),
        "objects": objects,
        "skipped_border_objects": skipped_border,
    }
    return result, annotated


def compare_synthetic(result: dict) -> list[dict]:
    """Compare the default synthetic scene against its known dimensions."""
    expected = [
        ("rotated plate", (680.5, 200.5), 22.0, 12.0),
        ("disk", (650.0, 510.0), 14.0, 14.0),
        ("plate", (929.5, 439.5), 16.0, 8.0),
    ]
    objs = result["objects"]
    if len(objs) != 3:
        raise ValueError(f"expected 3 synthetic objects, found {len(objs)}")
    rows = []
    for name, center, length, width in expected:
        obj = min(objs, key=lambda o: math.dist(o["center_px"], center))
        if name == "disk":
            rows.append({
                "object": name,
                "expected_diameter_mm": length,
                "measured_diameter_mm": obj["equivalent_diameter_mm"],
            })
        else:
            rows.append({
                "object": name,
                "expected_mm": [length, width],
                "measured_mm": [obj["length_mm"], obj["width_mm"]],
            })
    return rows


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--image", type=Path, help="existing 8-bit image containing a checkerboard and dark parts")
    source.add_argument("--generate", action="store_true", help="generate a new synthetic image (default)")
    parser.add_argument("--square-mm", type=float, help="checkerboard square side in mm (default synthetic: 5)")
    parser.add_argument(
        "--inner-corners", type=int, nargs=2, metavar=("COLS", "ROWS"), default=PATTERN
    )
    parser.add_argument("--output-dir", type=Path, default=Path("measurement-output"))
    args = parser.parse_args()
    if args.image and args.square_mm is None:
        parser.error("--square-mm is required with --image")

    try:
        args.output_dir.mkdir(parents=True, exist_ok=True)
        if args.image:
            image_path = args.image
        else:
            image_path = args.output_dir / "synthetic.png"
            generate_synthetic(image_path)
        image = cv2.imread(str(image_path), cv2.IMREAD_UNCHANGED)
        if image is None:
            raise ValueError(f"could not read image {image_path}")
        square = args.square_mm if args.square_mm is not None else SQUARE_MM
        result, annotated = measure(
            image, square_mm=square, pattern=tuple(args.inner_corners)
        )
        if not args.image and tuple(args.inner_corners) == PATTERN and square == SQUARE_MM:
            result["synthetic_ground_truth"] = compare_synthetic(result)
        if not cv2.imwrite(str(args.output_dir / "annotated.png"), annotated):
            raise OSError("could not write annotated image")
        text = json.dumps(result, indent=2, allow_nan=False)
        (args.output_dir / "measurements.json").write_text(text + "\n", encoding="utf-8")
        print(text)
    except (ValueError, OSError, cv2.error) as exc:
        parser.exit(2, f"error: {exc}" + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
