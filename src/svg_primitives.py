"""Core SVG geometry, typography measurement, and Cricut conversion utilities.

All geometry uses real millimeters (1 SVG viewBox unit = 1.0 mm) with the origin
at the top-left corner (0, 0). Only Python standard library modules plus the
local `/opt/homebrew/bin/rsvg-convert` binary are used.
"""

from __future__ import annotations

import copy
import json
import math
import re
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Iterable, Sequence
from xml.sax.saxutils import escape as xml_escape

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG_PATH = PROJECT_ROOT / "config.json"
RSVG_CONVERT_BIN = "/opt/homebrew/bin/rsvg-convert"

PX_TO_MM = 25.4 / 96.0
MM_TO_PX = 96.0 / 25.4
BEZIER_CIRCLE_K = 0.5522847498307936
DIN_CONDENSED_CAP_RATIO = 0.7240

SVG_NS = "http://www.w3.org/2000/svg"

VINYL_COLOR_KEYS = (
    "vinyl_maize_yellow_matte",
    "vinyl_white_matte",
    "vinyl_red_matte",
)
COLOR_KEY_TO_SLUG = {
    "vinyl_maize_yellow_matte": "yellow",
    "vinyl_white_matte": "white",
    "vinyl_red_matte": "red",
}

_PATH_TOKEN_RE = re.compile(
    r"[MmLlHhVvCcSsQqTtAaZz]|[-+]?(?:\d*\.\d+|\d+\.?)(?:[eE][-+]?\d+)?"
)
_RGB_PCT_RE = re.compile(
    r"rgb\(\s*([0-9.]+)%\s*,\s*([0-9.]+)%\s*,\s*([0-9.]+)%\s*\)"
)
_RGB_INT_RE = re.compile(
    r"rgb\(\s*([0-9.]+)\s*,\s*([0-9.]+)\s*,\s*([0-9.]+)\s*\)"
)


def fmt(value: float, decimals: int = 3) -> str:
    """Format a floating-point millimeter value cleanly without trailing noise."""
    rounded = round(value, decimals)
    if abs(rounded) < 10 ** (-decimals):
        rounded = 0.0
    text = f"{rounded:.{decimals}f}"
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text


def load_config(config_path: Path | str | None = None) -> dict[str, Any]:
    """Load `config.json` and apply dynamic parametric derivations."""
    path = Path(config_path) if config_path is not None else DEFAULT_CONFIG_PATH
    with path.open("r", encoding="utf-8") as fh:
        raw = json.load(fh)
    return resolve_dynamic_config(raw)


def resolve_dynamic_config(raw_config: dict[str, Any]) -> dict[str, Any]:
    """Return a deep copy of config with all parameterized coordinates resolved.

    Dynamically recomputes MoKo magnetic box placement and topper dimensions,
    Yeabett drill holder dimensions/position, PARFCO centering, and magnetic
    bar dimensions from `parameterized_accessories`.
    """
    cfg = copy.deepcopy(raw_config)
    panel_w = float(cfg["panels"]["width_mm"])
    panel_gap = float(cfg["panels"]["gap_between_panels_mm"])
    panel_count = int(cfg["panels"]["count"])
    cfg["panels"]["total_width_mm"] = round(
        panel_count * panel_w + (panel_count - 1) * panel_gap, 3
    )
    for idx, pdef in enumerate(cfg["panels"]["definitions"]):
        pdef["offset_x_mm"] = round(idx * (panel_w + panel_gap), 3)

    accessories = cfg.get("parameterized_accessories", {})
    moko = accessories.get("moko_magnetic_box", {})
    yeabett = accessories.get("yeabett_drill_holder", {})
    parfco = accessories.get("parfco_screwdriver_holder", {})
    magbar = accessories.get("magnetic_bar_30cm", {})

    hw_by_id: dict[str, dict[str, Any]] = {}
    for hw in cfg.get("hardware_placement", []):
        hw_type = hw.get("type")
        if hw_type == "moko_magnetic_box" and moko:
            bw = float(moko["width_mm"])
            bh = float(moko["height_mm"])
            center_x = float(moko.get("placement_center_x_mm", panel_w / 2.0))
            hw["width_mm"] = bw
            hw["height_mm"] = bh
            hw["x_mm"] = round(center_x - bw / 2.0, 3)
        elif hw_type == "yeabett_drill_holder" and yeabett:
            yw = float(yeabett["width_mm"])
            yh = float(yeabett["height_mm"])
            hw["width_mm"] = yw
            hw["height_mm"] = yh
            hw["x_mm"] = round((panel_w - yw) / 2.0, 3)
            hw["y_mm"] = float(yeabett["top_clearance_mm"])
        elif hw_type == "parfco_screwdriver_holder" and parfco:
            pw = float(parfco["width_mm"])
            ph = float(parfco["height_mm"])
            hw["width_mm"] = pw
            hw["height_mm"] = ph
            hw["x_mm"] = round((panel_w - pw) / 2.0, 3)
        elif hw_type == "magnetic_bar_30cm" and magbar:
            mw = float(magbar["width_mm"])
            mh = float(magbar["height_mm"])
            hw["width_mm"] = mw
            hw["height_mm"] = mh
            if "x_mm" not in hw:
                hw["x_mm"] = round((panel_w - mw) / 2.0, 3)
        hw_by_id[hw["id"]] = hw

    moko_hw = hw_by_id.get("hw_moko_box")
    for item in cfg.get("vinyl_items", []):
        if item.get("parameterized_from") == "moko_magnetic_box" and moko:
            bw = float(moko["width_mm"])
            bh = float(moko["height_mm"])
            side_ext = float(moko["topper_side_extension_mm"])
            protrusion = float(moko["topper_protrusion_above_mm"])
            center_x = float(moko.get("placement_center_x_mm", panel_w / 2.0))
            kit_w = round(bw + 2.0 * side_ext, 3)
            kit_h = round(protrusion + bh, 3)
            item["width_mm"] = kit_w
            item["height_mm"] = kit_h
            item["x_mm"] = round(center_x - kit_w / 2.0, 3)
            if moko_hw is not None:
                item["y_mm"] = round(float(moko_hw["y_mm"]) - protrusion, 3)
            item["rotate_90_for_cricut"] = kit_w > float(
                cfg["cricut"]["safe_nesting_width_mm"]
            )

    return cfg


def build_svg_document(
    width_mm: float,
    height_mm: float,
    body_lines: Sequence[str],
    extra_root_attrs: dict[str, str] | None = None,
) -> str:
    """Wrap SVG inner markup in a strict millimeter-scaled root `<svg>` element."""
    attrs = [
        'xmlns="http://www.w3.org/2000/svg"',
        f'width="{width_mm:.2f}mm"',
        f'height="{height_mm:.2f}mm"',
        f'viewBox="0 0 {width_mm:.2f} {height_mm:.2f}"',
    ]
    if extra_root_attrs:
        for k, v in extra_root_attrs.items():
            attrs.append(f'{k}="{xml_escape(str(v))}"')
    body = "\n".join(body_lines)
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        f"<svg {' '.join(attrs)}>\n"
        f"{body}\n"
        "</svg>\n"
    )


def cap_height_to_font_size(
    cap_height_mm: float,
    cap_ratio: float = DIN_CONDENSED_CAP_RATIO,
) -> float:
    """Convert desired uppercase letter physical height (mm) into SVG font-size."""
    return cap_height_mm / cap_ratio


def text_element(
    x: float,
    y: float,
    content: str,
    font_size_mm: float,
    fill: str,
    *,
    anchor: str = "middle",
    letter_spacing: float = 0.0,
    font_family: str = "DIN Condensed",
    font_weight: str = "bold",
    font_stretch: str = "condensed",
    transform: str | None = None,
    elem_id: str | None = None,
) -> str:
    """Create a clean SVG `<text>` element formatted for DIN Condensed / Pango."""
    attrs = [
        f'x="{fmt(x)}"',
        f'y="{fmt(y)}"',
        f'font-family="{xml_escape(font_family)}"',
        f'font-weight="{xml_escape(font_weight)}"',
    ]
    if font_stretch:
        attrs.append(f'font-stretch="{xml_escape(font_stretch)}"')
    attrs.extend(
        [
            f'font-size="{fmt(font_size_mm)}"',
            f'text-anchor="{xml_escape(anchor)}"',
            f'fill="{xml_escape(fill)}"',
            'stroke="none"',
        ]
    )
    if abs(letter_spacing) > 1e-6:
        attrs.append(f'letter-spacing="{fmt(letter_spacing)}"')
    if transform:
        attrs.append(f'transform="{xml_escape(transform)}"')
    if elem_id:
        attrs.append(f'id="{xml_escape(elem_id)}"')
    return f"  <text {' '.join(attrs)}>{xml_escape(content)}</text>"


def path_element(
    d: str,
    fill: str,
    *,
    fill_rule: str = "evenodd",
    elem_id: str | None = None,
    stroke: str = "none",
    stroke_width: float | None = None,
    extra_attrs: dict[str, str] | None = None,
) -> str:
    """Create a clean SVG `<path>` element."""
    attrs = [
        f'fill="{xml_escape(fill)}"',
        f'fill-rule="{xml_escape(fill_rule)}"',
        f'stroke="{xml_escape(stroke)}"',
    ]
    if stroke_width is not None and stroke != "none":
        attrs.append(f'stroke-width="{fmt(stroke_width)}"')
    if elem_id:
        attrs.append(f'id="{xml_escape(elem_id)}"')
    if extra_attrs:
        for k, v in extra_attrs.items():
            attrs.append(f'{k}="{xml_escape(str(v))}"')
    attrs.append(f'd="{d.strip()}"')
    return f"  <path {' '.join(attrs)}/>"


# ---------------------------------------------------------------------------
# Pure-vector closed path primitives (all in mm, M/L/C/Z only)
# ---------------------------------------------------------------------------


def rect_path(x: float, y: float, w: float, h: float, ccw: bool = False) -> str:
    """Return a closed rectangle subpath."""
    pts = [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]
    if ccw:
        pts.reverse()
    return _points_to_linear_path(pts)


def rounded_rect_path(
    x: float,
    y: float,
    w: float,
    h: float,
    r: float = 0.0,
    ccw: bool = False,
) -> str:
    """Return a closed rounded-rectangle subpath using cubic Beziers."""
    r = max(0.0, min(r, w / 2.0, h / 2.0))
    if r <= 1e-4:
        return rect_path(x, y, w, h, ccw=ccw)
    k = BEZIER_CIRCLE_K * r
    x0, x1 = x, x + w
    y0, y1 = y, y + h
    if not ccw:
        return (
            f"M {fmt(x0 + r)} {fmt(y0)} "
            f"L {fmt(x1 - r)} {fmt(y0)} "
            f"C {fmt(x1 - r + k)} {fmt(y0)} {fmt(x1)} {fmt(y0 + r - k)} {fmt(x1)} {fmt(y0 + r)} "
            f"L {fmt(x1)} {fmt(y1 - r)} "
            f"C {fmt(x1)} {fmt(y1 - r + k)} {fmt(x1 - r + k)} {fmt(y1)} {fmt(x1 - r)} {fmt(y1)} "
            f"L {fmt(x0 + r)} {fmt(y1)} "
            f"C {fmt(x0 + r - k)} {fmt(y1)} {fmt(x0)} {fmt(y1 - r + k)} {fmt(x0)} {fmt(y1 - r)} "
            f"L {fmt(x0)} {fmt(y0 + r)} "
            f"C {fmt(x0)} {fmt(y0 + r - k)} {fmt(x0 + r - k)} {fmt(y0)} {fmt(x0 + r)} {fmt(y0)} Z"
        )
    return (
        f"M {fmt(x0 + r)} {fmt(y0)} "
        f"C {fmt(x0 + r - k)} {fmt(y0)} {fmt(x0)} {fmt(y0 + r - k)} {fmt(x0)} {fmt(y0 + r)} "
        f"L {fmt(x0)} {fmt(y1 - r)} "
        f"C {fmt(x0)} {fmt(y1 - r + k)} {fmt(x0 + r - k)} {fmt(y1)} {fmt(x0 + r)} {fmt(y1)} "
        f"L {fmt(x1 - r)} {fmt(y1)} "
        f"C {fmt(x1 - r + k)} {fmt(y1)} {fmt(x1)} {fmt(y1 - r + k)} {fmt(x1)} {fmt(y1 - r)} "
        f"L {fmt(x1)} {fmt(y0 + r)} "
        f"C {fmt(x1)} {fmt(y0 + r - k)} {fmt(x1 - r + k)} {fmt(y0)} {fmt(x1 - r)} {fmt(y0)} Z"
    )


def chamfered_rect_path(
    x: float,
    y: float,
    w: float,
    h: float,
    c: float = 2.0,
    ccw: bool = False,
) -> str:
    """Return a rectangle with 45-degree industrial corner chamfers."""
    c = max(0.0, min(c, w / 2.0 - 0.1, h / 2.0 - 0.1))
    pts = [
        (x + c, y),
        (x + w - c, y),
        (x + w, y + c),
        (x + w, y + h - c),
        (x + w - c, y + h),
        (x + c, y + h),
        (x, y + h - c),
        (x, y + c),
    ]
    if ccw:
        pts.reverse()
    return _points_to_linear_path(pts)


def ellipse_path(
    cx: float,
    cy: float,
    rx: float,
    ry: float,
    ccw: bool = False,
) -> str:
    """Return a closed ellipse subpath using 4 cubic Bezier segments."""
    kx = BEZIER_CIRCLE_K * rx
    ky = BEZIER_CIRCLE_K * ry
    if not ccw:
        return (
            f"M {fmt(cx)} {fmt(cy - ry)} "
            f"C {fmt(cx + kx)} {fmt(cy - ry)} {fmt(cx + rx)} {fmt(cy - ky)} {fmt(cx + rx)} {fmt(cy)} "
            f"C {fmt(cx + rx)} {fmt(cy + ky)} {fmt(cx + kx)} {fmt(cy + ry)} {fmt(cx)} {fmt(cy + ry)} "
            f"C {fmt(cx - kx)} {fmt(cy + ry)} {fmt(cx - rx)} {fmt(cy + ky)} {fmt(cx - rx)} {fmt(cy)} "
            f"C {fmt(cx - rx)} {fmt(cy - ky)} {fmt(cx - kx)} {fmt(cy - ry)} {fmt(cx)} {fmt(cy - ry)} Z"
        )
    return (
        f"M {fmt(cx)} {fmt(cy - ry)} "
        f"C {fmt(cx - kx)} {fmt(cy - ry)} {fmt(cx - rx)} {fmt(cy - ky)} {fmt(cx - rx)} {fmt(cy)} "
        f"C {fmt(cx - rx)} {fmt(cy + ky)} {fmt(cx - kx)} {fmt(cy + ry)} {fmt(cx)} {fmt(cy + ry)} "
        f"C {fmt(cx + kx)} {fmt(cy + ry)} {fmt(cx + rx)} {fmt(cy + ky)} {fmt(cx + rx)} {fmt(cy)} "
        f"C {fmt(cx + rx)} {fmt(cy - ky)} {fmt(cx + kx)} {fmt(cy - ry)} {fmt(cx)} {fmt(cy - ry)} Z"
    )


def circle_path(cx: float, cy: float, r: float, ccw: bool = False) -> str:
    """Return a closed circle subpath."""
    return ellipse_path(cx, cy, r, r, ccw=ccw)


def capsule_path(x: float, y: float, w: float, h: float, ccw: bool = False) -> str:
    """Return a stadium/capsule subpath (fully rounded along the shorter axis)."""
    return rounded_rect_path(x, y, w, h, r=min(w, h) / 2.0, ccw=ccw)


def _points_to_linear_path(points: Sequence[tuple[float, float]]) -> str:
    if not points:
        return ""
    parts = [f"M {fmt(points[0][0])} {fmt(points[0][1])}"]
    for px, py in points[1:]:
        parts.append(f"L {fmt(px)} {fmt(py)}")
    parts.append("Z")
    return " ".join(parts)


def polygon_path(
    vertices: Sequence[tuple[float, ...]],
    default_radius: float = 0.0,
    ccw: bool = False,
) -> str:
    """Build a closed polygon path with optional per-vertex corner fillets.

    Each vertex may be `(x, y)` using `default_radius` or `(x, y, r)` for a
    custom corner radius at that vertex. Smooth corners use cubic Beziers.
    """
    pts: list[tuple[float, float, float]] = []
    for v in vertices:
        if len(v) == 2:
            pts.append((float(v[0]), float(v[1]), float(default_radius)))
        else:
            pts.append((float(v[0]), float(v[1]), float(v[2])))
    if ccw:
        pts.reverse()
    n = len(pts)
    if n < 3:
        return ""

    segments: list[str] = []
    first_start: tuple[float, float] | None = None

    for i in range(n):
        p_prev = pts[(i - 1) % n]
        p_curr = pts[i]
        p_next = pts[(i + 1) % n]

        v1x, v1y = p_prev[0] - p_curr[0], p_prev[1] - p_curr[1]
        v2x, v2y = p_next[0] - p_curr[0], p_next[1] - p_curr[1]
        len1 = math.hypot(v1x, v1y)
        len2 = math.hypot(v2x, v2y)

        r = max(0.0, p_curr[2])
        if len1 < 1e-6 or len2 < 1e-6 or r <= 1e-4:
            if first_start is None:
                first_start = (p_curr[0], p_curr[1])
                segments.append(f"M {fmt(p_curr[0])} {fmt(p_curr[1])}")
            else:
                segments.append(f"L {fmt(p_curr[0])} {fmt(p_curr[1])}")
            continue

        u1x, u1y = v1x / len1, v1y / len1
        u2x, u2y = v2x / len2, v2y / len2
        dot = max(-1.0, min(1.0, u1x * u2x + u1y * u2y))
        angle = math.acos(dot)
        if angle < 1e-3 or abs(math.pi - angle) < 1e-3:
            if first_start is None:
                first_start = (p_curr[0], p_curr[1])
                segments.append(f"M {fmt(p_curr[0])} {fmt(p_curr[1])}")
            else:
                segments.append(f"L {fmt(p_curr[0])} {fmt(p_curr[1])}")
            continue

        half_tan = math.tan(angle / 2.0)
        dist = min(r / half_tan, len1 * 0.45, len2 * 0.45)
        start_x = p_curr[0] + u1x * dist
        start_y = p_curr[1] + u1y * dist
        end_x = p_curr[0] + u2x * dist
        end_y = p_curr[1] + u2y * dist

        # Cubic Bezier approximation of circular fillet
        ctrl_factor = 0.55228475
        c1x = start_x + (p_curr[0] - start_x) * ctrl_factor
        c1y = start_y + (p_curr[1] - start_y) * ctrl_factor
        c2x = end_x + (p_curr[0] - end_x) * ctrl_factor
        c2y = end_y + (p_curr[1] - end_y) * ctrl_factor

        if first_start is None:
            first_start = (start_x, start_y)
            segments.append(f"M {fmt(start_x)} {fmt(start_y)}")
        else:
            segments.append(f"L {fmt(start_x)} {fmt(start_y)}")
        segments.append(
            f"C {fmt(c1x)} {fmt(c1y)} {fmt(c2x)} {fmt(c2y)} {fmt(end_x)} {fmt(end_y)}"
        )

    segments.append("Z")
    return " ".join(segments)


def transform_points(
    points: Iterable[tuple[float, ...]],
    *,
    dx: float = 0.0,
    dy: float = 0.0,
    angle_deg: float = 0.0,
    cx: float = 0.0,
    cy: float = 0.0,
    sx: float = 1.0,
    sy: float = 1.0,
) -> list[tuple[float, ...]]:
    """Transform 2D vertices `(x, y)` or `(x, y, r)` around pivot `(cx, cy)`."""
    rad = math.radians(angle_deg)
    ca, sa = math.cos(rad), math.sin(rad)
    result: list[tuple[float, ...]] = []
    for pt in points:
        x = (float(pt[0]) - cx) * sx
        y = (float(pt[1]) - cy) * sy
        rx = x * ca - y * sa + cx + dx
        ry = x * sa + y * ca + cy + dy
        if len(pt) > 2:
            result.append((rx, ry, float(pt[2]) * min(abs(sx), abs(sy))))
        else:
            result.append((rx, ry))
    return result


def regular_polygon_points(
    cx: float,
    cy: float,
    radius: float,
    sides: int,
    angle_offset_deg: float = -90.0,
) -> list[tuple[float, float]]:
    """Return vertices of a regular N-gon centered at `(cx, cy)`."""
    pts: list[tuple[float, float]] = []
    for i in range(sides):
        ang = math.radians(angle_offset_deg + i * 360.0 / sides)
        pts.append((cx + radius * math.cos(ang), cy + radius * math.sin(ang)))
    return pts


def star_polygon_points(
    cx: float,
    cy: float,
    r_outer: float,
    r_inner: float,
    lobes: int,
    angle_offset_deg: float = -90.0,
) -> list[tuple[float, float]]:
    """Return alternating outer/inner vertices for a star or Torx icon."""
    pts: list[tuple[float, float]] = []
    step = 180.0 / lobes
    for i in range(lobes * 2):
        r = r_outer if i % 2 == 0 else r_inner
        ang = math.radians(angle_offset_deg + i * step)
        pts.append((cx + r * math.cos(ang), cy + r * math.sin(ang)))
    return pts


# ---------------------------------------------------------------------------
# SVG path parsing, affine transforms, bbox evaluation, and Cricut conversion
# ---------------------------------------------------------------------------


def parse_path_d(d: str) -> list[tuple[str, list[float]]]:
    """Parse an SVG path `d` attribute into a list of `(command, args)` tuples."""
    tokens = _PATH_TOKEN_RE.findall(d)
    commands: list[tuple[str, list[float]]] = []
    idx = 0
    cmd = ""
    arg_counts = {
        "M": 2,
        "m": 2,
        "L": 2,
        "l": 2,
        "H": 1,
        "h": 1,
        "V": 1,
        "v": 1,
        "C": 6,
        "c": 6,
        "S": 4,
        "s": 4,
        "Q": 4,
        "q": 4,
        "T": 2,
        "t": 2,
        "A": 7,
        "a": 7,
        "Z": 0,
        "z": 0,
    }

    while idx < len(tokens):
        tok = tokens[idx]
        if tok in arg_counts:
            cmd = tok
            idx += 1
            if cmd in ("Z", "z"):
                commands.append(("Z", []))
                continue
        if not cmd:
            raise ValueError(f"Unexpected token before command in path: {tok!r}")
        need = arg_counts[cmd]
        if idx + need > len(tokens):
            break
        nums = [float(tokens[idx + j]) for j in range(need)]
        idx += need
        commands.append((cmd, nums))
        if cmd == "M":
            cmd = "L"
        elif cmd == "m":
            cmd = "l"
    return commands


def strip_orphan_moves(
    commands: Sequence[tuple[str, list[float]]],
) -> list[tuple[str, list[float]]]:
    """Remove trailing or consecutive degenerate `M` commands emitted by Cairo."""
    cleaned: list[tuple[str, list[float]]] = []
    for cmd, args in commands:
        if cmd in ("M", "m") and cleaned and cleaned[-1][0] in ("M", "m"):
            cleaned[-1] = (cmd, args)
        else:
            cleaned.append((cmd, args))
    while cleaned and cleaned[-1][0] in ("M", "m"):
        cleaned.pop()
    return cleaned


def transform_path_d(
    d: str,
    *,
    a: float = 1.0,
    b: float = 0.0,
    c: float = 0.0,
    d_mat: float = 1.0,
    e: float = 0.0,
    f: float = 0.0,
    decimals: int = 3,
) -> str:
    """Apply a 2D affine matrix `[a c e; b d_mat f]` to an absolute SVG path `d`.

    Supports `M, L, H, V, C, S, Q, T, Z` (converting `H`/`V` to `L` so arbitrary
    rotations remain exact).
    """
    cmds = strip_orphan_moves(parse_path_d(d))
    out: list[str] = []
    cur_x, cur_y = 0.0, 0.0
    sub_x, sub_y = 0.0, 0.0

    def tx(x: float, y: float) -> tuple[float, float]:
        return (a * x + c * y + e, b * x + d_mat * y + f)

    for cmd, args in cmds:
        if cmd == "Z":
            out.append("Z")
            cur_x, cur_y = sub_x, sub_y
        elif cmd in ("M", "L", "T"):
            x, y = args[0], args[1]
            nx, ny = tx(x, y)
            out.append(f"{cmd} {fmt(nx, decimals)} {fmt(ny, decimals)}")
            cur_x, cur_y = x, y
            if cmd == "M":
                sub_x, sub_y = x, y
        elif cmd in ("m", "l", "t"):
            x, y = cur_x + args[0], cur_y + args[1]
            nx, ny = tx(x, y)
            out.append(f"{cmd.upper()} {fmt(nx, decimals)} {fmt(ny, decimals)}")
            cur_x, cur_y = x, y
            if cmd == "m":
                sub_x, sub_y = x, y
        elif cmd == "H":
            x, y = args[0], cur_y
            nx, ny = tx(x, y)
            out.append(f"L {fmt(nx, decimals)} {fmt(ny, decimals)}")
            cur_x = x
        elif cmd == "h":
            x, y = cur_x + args[0], cur_y
            nx, ny = tx(x, y)
            out.append(f"L {fmt(nx, decimals)} {fmt(ny, decimals)}")
            cur_x = x
        elif cmd == "V":
            x, y = cur_x, args[0]
            nx, ny = tx(x, y)
            out.append(f"L {fmt(nx, decimals)} {fmt(ny, decimals)}")
            cur_y = y
        elif cmd == "v":
            x, y = cur_x, cur_y + args[0]
            nx, ny = tx(x, y)
            out.append(f"L {fmt(nx, decimals)} {fmt(ny, decimals)}")
            cur_y = y
        elif cmd == "C":
            p1 = tx(args[0], args[1])
            p2 = tx(args[2], args[3])
            p3 = tx(args[4], args[5])
            out.append(
                f"C {fmt(p1[0], decimals)} {fmt(p1[1], decimals)} "
                f"{fmt(p2[0], decimals)} {fmt(p2[1], decimals)} "
                f"{fmt(p3[0], decimals)} {fmt(p3[1], decimals)}"
            )
            cur_x, cur_y = args[4], args[5]
        elif cmd == "c":
            p1 = tx(cur_x + args[0], cur_y + args[1])
            p2 = tx(cur_x + args[2], cur_y + args[3])
            p3 = tx(cur_x + args[4], cur_y + args[5])
            out.append(
                f"C {fmt(p1[0], decimals)} {fmt(p1[1], decimals)} "
                f"{fmt(p2[0], decimals)} {fmt(p2[1], decimals)} "
                f"{fmt(p3[0], decimals)} {fmt(p3[1], decimals)}"
            )
            cur_x += args[4]
            cur_y += args[5]
        elif cmd in ("S", "Q"):
            p1 = tx(args[0], args[1])
            p2 = tx(args[2], args[3])
            out.append(
                f"{cmd} {fmt(p1[0], decimals)} {fmt(p1[1], decimals)} "
                f"{fmt(p2[0], decimals)} {fmt(p2[1], decimals)}"
            )
            cur_x, cur_y = args[2], args[3]
        elif cmd in ("s", "q"):
            p1 = tx(cur_x + args[0], cur_y + args[1])
            p2 = tx(cur_x + args[2], cur_y + args[3])
            out.append(
                f"{cmd.upper()} {fmt(p1[0], decimals)} {fmt(p1[1], decimals)} "
                f"{fmt(p2[0], decimals)} {fmt(p2[1], decimals)}"
            )
            cur_x += args[2]
            cur_y += args[3]
        else:
            raise ValueError(f"Unsupported path command during affine transform: {cmd}")
    return " ".join(out)


def scale_path_px_to_mm(d: str, decimals: int = 3) -> str:
    """Scale a Cairo 96-DPI pixel path string to exact millimeters."""
    return transform_path_d(d, a=PX_TO_MM, d_mat=PX_TO_MM, decimals=decimals)


def rotate_90_cw_and_translate_path_d(
    d: str,
    orig_height_mm: float,
    dx_mm: float = 0.0,
    dy_mm: float = 0.0,
    decimals: int = 3,
) -> str:
    """Rotate a `W x H` path 90 degrees clockwise into `H x W`, then translate."""
    # x' = (orig_height_mm - y) + dx_mm
    # y' = x + dy_mm
    return transform_path_d(
        d,
        a=0.0,
        b=1.0,
        c=-1.0,
        d_mat=0.0,
        e=orig_height_mm + dx_mm,
        f=dy_mm,
        decimals=decimals,
    )


def translate_path_d(d: str, dx_mm: float, dy_mm: float, decimals: int = 3) -> str:
    """Translate an SVG path `d` by `(dx_mm, dy_mm)`."""
    return transform_path_d(d, a=1.0, d_mat=1.0, e=dx_mm, f=dy_mm, decimals=decimals)


def _eval_cubic(p0: float, p1: float, p2: float, p3: float, t: float) -> float:
    mt = 1.0 - t
    return (
        mt * mt * mt * p0
        + 3.0 * mt * mt * t * p1
        + 3.0 * mt * t * t * p2
        + t * t * t * p3
    )


def _cubic_extrema_t(p0: float, p1: float, p2: float, p3: float) -> list[float]:
    """Return interior parameter values `t in (0, 1)` where dB/dt = 0."""
    a = -p0 + 3.0 * p1 - 3.0 * p2 + p3
    b = 2.0 * (p0 - 2.0 * p1 + p2)
    c = p1 - p0
    roots: list[float] = []
    if abs(a) < 1e-12:
        if abs(b) > 1e-12:
            t = -c / b
            if 0.0 < t < 1.0:
                roots.append(t)
        return roots
    disc = b * b - 4.0 * a * c
    if disc >= 0.0:
        sq = math.sqrt(disc)
        for t in ((-b - sq) / (2.0 * a), (-b + sq) / (2.0 * a)):
            if 0.0 < t < 1.0:
                roots.append(t)
    return roots


def path_d_bbox(d: str) -> tuple[float, float, float, float]:
    """Compute exact tight bounding box `(min_x, min_y, max_x, max_y)` of path `d`."""
    cmds = strip_orphan_moves(parse_path_d(d))
    xs: list[float] = []
    ys: list[float] = []
    cur_x, cur_y = 0.0, 0.0
    sub_x, sub_y = 0.0, 0.0

    for cmd, args in cmds:
        if cmd == "Z":
            cur_x, cur_y = sub_x, sub_y
        elif cmd in ("M", "L", "T"):
            cur_x, cur_y = args[0], args[1]
            xs.append(cur_x)
            ys.append(cur_y)
            if cmd == "M":
                sub_x, sub_y = cur_x, cur_y
        elif cmd == "H":
            cur_x = args[0]
            xs.append(cur_x)
            ys.append(cur_y)
        elif cmd == "V":
            cur_y = args[0]
            xs.append(cur_x)
            ys.append(cur_y)
        elif cmd == "C":
            x1, y1, x2, y2, x3, y3 = args
            xs.append(x3)
            ys.append(y3)
            for t in _cubic_extrema_t(cur_x, x1, x2, x3):
                xs.append(_eval_cubic(cur_x, x1, x2, x3, t))
            for t in _cubic_extrema_t(cur_y, y1, y2, y3):
                ys.append(_eval_cubic(cur_y, y1, y2, y3, t))
            cur_x, cur_y = x3, y3
        elif cmd in ("Q", "S"):
            xs.extend([args[0], args[2]])
            ys.extend([args[1], args[3]])
            cur_x, cur_y = args[2], args[3]

    if not xs:
        return (0.0, 0.0, 0.0, 0.0)
    return (min(xs), min(ys), max(xs), max(ys))


def svg_tight_bbox(svg_text: str) -> tuple[float, float, float, float]:
    """Compute exact global tight bounding box across all `<path>` elements."""
    root = ET.fromstring(svg_text)
    min_x, min_y = float("inf"), float("inf")
    max_x, max_y = float("-inf"), float("-inf")
    for elem in root.iter(f"{{{SVG_NS}}}path"):
        d = elem.attrib.get("d", "").strip()
        if not d:
            continue
        bx0, by0, bx1, by1 = path_d_bbox(d)
        min_x = min(min_x, bx0)
        min_y = min(min_y, by0)
        max_x = max(max_x, bx1)
        max_y = max(max_y, by1)
    if min_x == float("inf"):
        return (0.0, 0.0, 0.0, 0.0)
    return (min_x, min_y, max_x, max_y)


def parse_svg_fill_to_rgb(fill_str: str | None) -> tuple[float, float, float] | None:
    """Parse hex or CSS `rgb(...)` string (including Cairo percentage rgb) to 0..255."""
    if not fill_str:
        return None
    s = fill_str.strip().lower()
    if s in ("none", "transparent"):
        return None
    if s.startswith("#"):
        h = s[1:]
        if len(h) == 3:
            h = "".join(ch * 2 for ch in h)
        if len(h) == 6:
            return (float(int(h[0:2], 16)), float(int(h[2:4], 16)), float(int(h[4:6], 16)))
        return None
    m_pct = _RGB_PCT_RE.fullmatch(s)
    if m_pct:
        return (
            float(m_pct.group(1)) * 2.55,
            float(m_pct.group(2)) * 2.55,
            float(m_pct.group(3)) * 2.55,
        )
    m_int = _RGB_INT_RE.fullmatch(s)
    if m_int:
        return (float(m_int.group(1)), float(m_int.group(2)), float(m_int.group(3)))
    return None


def snap_fill_to_vinyl_palette(
    fill_str: str | None,
    cfg: dict[str, Any],
    fallback_color_key: str = "vinyl_maize_yellow_matte",
) -> tuple[str, str]:
    """Map a Cairo/SVG fill string to the nearest official vinyl `(color_key, hex)`."""
    rgb = parse_svg_fill_to_rgb(fill_str)
    palette = cfg["palette"]
    if rgb is None:
        return fallback_color_key, str(palette[fallback_color_key]["hex"])

    best_key = fallback_color_key
    best_dist = float("inf")
    for ck in VINYL_COLOR_KEYS:
        entry = palette[ck]
        pr, pg, pb = [float(v) for v in entry["rgb"]]
        dist = (rgb[0] - pr) ** 2 + (rgb[1] - pg) ** 2 + (rgb[2] - pb) ** 2
        if dist < best_dist:
            best_dist = dist
            best_key = ck
    return best_key, str(palette[best_key]["hex"])


def run_rsvg_to_svg(svg_content: str) -> str:
    """Invoke `rsvg-convert -f svg` to convert text/transforms into pure paths."""
    proc = subprocess.run(
        [RSVG_CONVERT_BIN, "-f", "svg"],
        input=svg_content.encode("utf-8"),
        capture_output=True,
        check=True,
    )
    return proc.stdout.decode("utf-8")


def render_svg_to_png(
    svg_path: Path | str,
    png_path: Path | str,
    width_px: int,
    background: str | None = None,
) -> None:
    """Rasterize an SVG file to PNG at a target pixel width via `rsvg-convert`."""
    cmd = [RSVG_CONVERT_BIN, "-w", str(width_px), "-o", str(png_path)]
    if background:
        cmd.extend(["-b", background])
    cmd.append(str(svg_path))
    subprocess.run(cmd, check=True, capture_output=True)


def measure_text_bbox(
    content: str,
    font_size_mm: float,
    *,
    letter_spacing: float = 0.0,
    font_family: str = "DIN Condensed",
    font_weight: str = "bold",
    font_stretch: str = "condensed",
) -> tuple[float, float, float, float]:
    """Measure exact rendered `(min_x, min_y, max_x, max_y)` in mm of a text element
    placed at `x=200, y=200` with `text-anchor="middle"`.
    """
    probe = build_svg_document(
        600.0,
        400.0,
        [
            text_element(
                300.0,
                200.0,
                content,
                font_size_mm,
                "#000000",
                anchor="middle",
                letter_spacing=letter_spacing,
                font_family=font_family,
                font_weight=font_weight,
                font_stretch=font_stretch,
            )
        ],
    )
    out_svg = run_rsvg_to_svg(probe)
    root = ET.fromstring(out_svg)
    min_x, min_y = float("inf"), float("inf")
    max_x, max_y = float("-inf"), float("-inf")
    for elem in root.iter(f"{{{SVG_NS}}}path"):
        d_px = elem.attrib.get("d", "").strip()
        if not d_px:
            continue
        d_mm = scale_path_px_to_mm(d_px)
        bx0, by0, bx1, by1 = path_d_bbox(d_mm)
        min_x = min(min_x, bx0)
        min_y = min(min_y, by0)
        max_x = max(max_x, bx1)
        max_y = max(max_y, by1)
    if min_x == float("inf"):
        return (0.0, 0.0, 0.0, 0.0)
    return (min_x, min_y, max_x, max_y)


def extract_cricut_paths_from_editable(
    editable_svg: str,
    cfg: dict[str, Any],
    fallback_color_key: str = "vinyl_maize_yellow_matte",
) -> list[tuple[str, str, str, str]]:
    """Convert editable SVG to `(d_mm, fill_rule, color_key, fill_hex)` via rsvg-convert."""
    raw_svg = run_rsvg_to_svg(editable_svg)
    root = ET.fromstring(raw_svg)
    paths: list[tuple[str, str, str, str]] = []
    for elem in root.iter(f"{{{SVG_NS}}}path"):
        d_px = elem.attrib.get("d", "").strip()
        if not d_px:
            continue
        d_mm = scale_path_px_to_mm(d_px, decimals=3)
        if not d_mm:
            continue
        fill_rule = elem.attrib.get("fill-rule", "evenodd")
        if fill_rule not in ("evenodd", "nonzero"):
            fill_rule = "evenodd"
        color_key, fill_hex = snap_fill_to_vinyl_palette(
            elem.attrib.get("fill"), cfg, fallback_color_key=fallback_color_key
        )
        paths.append((d_mm, fill_rule, color_key, fill_hex))
    return paths


def convert_editable_svg_to_cricut(
    editable_svg: str,
    width_mm: float,
    height_mm: float,
    cfg: dict[str, Any],
    item_id: str,
    fallback_color_key: str = "vinyl_maize_yellow_matte",
) -> str:
    """Convert an editable SVG into a pure-path multicolor Cricut Design Space SVG.

    Guarantees:
    - Root `width` and `height` in exact millimeters (`1:1` scale).
    - Zero `<text>`, `<defs>`, `<clipPath>`, `<mask>`, `<image>`, or active `stroke`.
    - Preserves real vinyl colors (`#F4B41A`, `#F4F4F0`, `#D62828`) grouped by color
      under `<g id="{item_id}_{color_slug}">` (yellow -> white -> red paint order).
    """
    extracted = extract_cricut_paths_from_editable(
        editable_svg, cfg, fallback_color_key=fallback_color_key
    )
    by_color: dict[str, list[tuple[str, str, str]]] = {}
    for d_mm, fill_rule, color_key, fill_hex in extracted:
        by_color.setdefault(color_key, []).append((d_mm, fill_rule, fill_hex))

    body_lines: list[str] = []
    for ck in VINYL_COLOR_KEYS:
        entries = by_color.get(ck)
        if not entries:
            continue
        slug = COLOR_KEY_TO_SLUG[ck]
        body_lines.append(f'  <g id="{xml_escape(item_id)}_{slug}">')
        for d_mm, fill_rule, fill_hex in entries:
            body_lines.append(
                f'    <path fill="{xml_escape(fill_hex)}" fill-rule="{fill_rule}" '
                f'stroke="none" d="{d_mm}"/>'
            )
        body_lines.append("  </g>")
    return build_svg_document(width_mm, height_mm, body_lines)
