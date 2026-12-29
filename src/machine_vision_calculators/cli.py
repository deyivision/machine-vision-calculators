"""Command-line interface. All results are printed as JSON."""

from __future__ import annotations

import argparse
import json
import sys
from typing import Sequence

from . import __version__
from .core import SENSOR_PRESETS, focal_length, line_scan, telecentric_fov


def _sensor_args(parser: argparse.ArgumentParser, height: bool = False) -> None:
    parser.add_argument("--preset", choices=sorted(SENSOR_PRESETS), help="use a sensor preset")
    parser.add_argument("--horizontal-pixels", type=int, help="horizontal sensor pixels")
    if height:
        parser.add_argument("--vertical-pixels", type=int, help="vertical sensor pixels")
    parser.add_argument("--pixel-um", type=float, help="sensor pixel size in micrometres")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="mvcalc", description="Machine vision selection calculators. Output is JSON."
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    line = sub.add_parser("line-scan", help="line-scan sensor size and line rate")
    line.add_argument("--width-mm", type=float, required=True, help="inspected width in mm")
    line.add_argument("--defect-mm", type=float, required=True, help="smallest defect in mm")
    line.add_argument("--pixels-per-defect", type=float, default=3, help="default: 3")
    line.add_argument("--speed-m-per-min", type=float, required=True, help="line speed in m/min")

    focal = sub.add_parser("focal-length", help="thin-lens focal length")
    _sensor_args(focal)
    focal.add_argument("--fov-width-mm", type=float, required=True)
    focal.add_argument("--working-distance-mm", type=float, required=True)

    tele = sub.add_parser("telecentric", help="telecentric lens field of view")
    _sensor_args(tele, height=True)
    tele.add_argument("--magnification", type=float, required=True, help="image size / object size")
    tele.add_argument("--target-fov-width-mm", type=float)

    sub.add_parser("presets", help="list sensor presets")
    return parser


def _resolve_sensor(parser: argparse.ArgumentParser, args: argparse.Namespace, height: bool) -> dict:
    values = {
        "horizontal_pixels": args.horizontal_pixels,
        "pixel_um": args.pixel_um,
    }
    if height:
        values["vertical_pixels"] = args.vertical_pixels
    if args.preset:
        if any(v is not None for v in values.values()):
            parser.error("use either --preset or custom sensor values, not both")
        h, v, p = SENSOR_PRESETS[args.preset]
        values = {"horizontal_pixels": h, "pixel_um": p}
        if height:
            values["vertical_pixels"] = v
    missing = ["--" + k.replace("_", "-") for k, v in values.items() if v is None]
    if missing:
        parser.error("provide --preset or all custom sensor values; missing " + ", ".join(missing))
    return values


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "presets":
            data = {
                name: {"horizontal_pixels": h, "vertical_pixels": v, "pixel_um": p}
                for name, (h, v, p) in SENSOR_PRESETS.items()
            }
        elif args.command == "line-scan":
            data = line_scan(
                width_mm=args.width_mm,
                defect_mm=args.defect_mm,
                pixels_per_defect=args.pixels_per_defect,
                speed_m_per_min=args.speed_m_per_min,
            ).to_dict()
        elif args.command == "focal-length":
            data = focal_length(
                **_resolve_sensor(parser, args, False),
                fov_width_mm=args.fov_width_mm,
                working_distance_mm=args.working_distance_mm,
            ).to_dict()
        else:
            data = telecentric_fov(
                **_resolve_sensor(parser, args, True),
                magnification=args.magnification,
                target_fov_width_mm=args.target_fov_width_mm,
            ).to_dict()
        print(json.dumps(data, indent=2, allow_nan=False))
    except ValueError as exc:
        print(f"mvcalc: error: {exc}", file=sys.stderr)
        return 2
    return 0
