"""Automated geometry, tricolor Cricut purity, nesting, and parameterization QA suite.

Usage:
    /opt/homebrew/bin/python3 src/verify_outputs.py --phase 1
    /opt/homebrew/bin/python3 src/verify_outputs.py --phase 2
    /opt/homebrew/bin/python3 src/verify_outputs.py --all

Exits with code 0 only if every blocking assertion passes with 0 errors.
"""

from __future__ import annotations

import argparse
import copy
import json
import math
import re
import struct
import subprocess
import sys
import xml.etree.ElementTree as ET
import zlib
from pathlib import Path
from typing import Any

from manual_builder import build_latex_source
from svg_primitives import (
    DEFAULT_CONFIG_PATH,
    PROJECT_ROOT,
    RSVG_CONVERT_BIN,
    SVG_NS,
    VINYL_COLOR_KEYS,
    build_svg_document,
    load_config,
    path_d_bbox,
    resolve_dynamic_config,
)
from tool_silhouettes import build_item_svgs
from web_planner_generator import build_web_catalog_data

FORBIDDEN_CRICUT_TAGS = {
    "text",
    "tspan",
    "image",
    "mask",
    "clipPath",
    "defs",
    "use",
    "rect",
    "circle",
    "ellipse",
    "line",
    "polyline",
    "polygon",
}


def _local_tag(tag: str) -> str:
    if "}" in tag:
        return tag.split("}", 1)[1]
    return tag


def _parse_mm_attr(val: str | None) -> float | None:
    if not val or not val.endswith("mm"):
        return None
    try:
        return float(val[:-2])
    except ValueError:
        return None


def _rects_overlap(
    a: tuple[float, float, float, float],
    b: tuple[float, float, float, float],
    tol: float = 1e-6,
) -> bool:
    return (
        a[0] < b[2] - tol
        and a[2] > b[0] + tol
        and a[1] < b[3] - tol
        and a[3] > b[1] + tol
    )


def _rect_distance(
    a: tuple[float, float, float, float],
    b: tuple[float, float, float, float],
) -> float:
    dx = max(0.0, b[0] - a[2], a[0] - b[2])
    dy = max(0.0, b[1] - a[3], a[1] - b[3])
    return math.hypot(dx, dy)


def _point_to_rect_distance(
    px: float, py: float, rect: tuple[float, float, float, float]
) -> float:
    dx = max(rect[0] - px, 0.0, px - rect[2])
    dy = max(rect[1] - py, 0.0, py - rect[3])
    return math.hypot(dx, dy)


def _svg_paths_bbox(root: ET.Element) -> tuple[float, float, float, float] | None:
    min_x, min_y = float("inf"), float("inf")
    max_x, max_y = float("-inf"), float("-inf")
    found = False
    for elem in root.iter():
        if _local_tag(elem.tag) == "path":
            d = elem.attrib.get("d", "").strip()
            if not d:
                continue
            bx0, by0, bx1, by1 = path_d_bbox(d)
            min_x = min(min_x, bx0)
            min_y = min(min_y, by0)
            max_x = max(max_x, bx1)
            max_y = max(max_y, by1)
            found = True
    return (min_x, min_y, max_x, max_y) if found else None


def _paeth(a: int, b: int, c: int) -> int:
    p = a + b - c
    pa = abs(p - a)
    pb = abs(p - b)
    pc = abs(p - c)
    if pa <= pb and pa <= pc:
        return a
    if pb <= pc:
        return b
    return c


def _count_dark_overlap_pixels_png(png_bytes: bytes, threshold: int = 96) -> int:
    """Decode an 8-bit RGB/RGBA PNG using pure stdlib and count pixels with R < threshold.

    When multiple paths are rendered at `fill="#000000" fill-opacity="0.5"` over
    a `#FFFFFF` background:
    - Background pixel: 255
    - Single path coverage: ~128
    - Two overlapping same-color paths: ~64 (< 96)
    """
    pos = 8
    width = height = bit_depth = color_type = 0
    idat_chunks: list[bytes] = []
    while pos + 8 <= len(png_bytes):
        length, ctype = struct.unpack(">I4s", png_bytes[pos : pos + 8])
        data = png_bytes[pos + 8 : pos + 8 + length]
        pos += 12 + length
        if ctype == b"IHDR":
            width, height, bit_depth, color_type = struct.unpack(">IIBB", data[:10])
        elif ctype == b"IDAT":
            idat_chunks.append(data)
        elif ctype == b"IEND":
            break

    if bit_depth != 8 or color_type not in (2, 6) or width <= 0 or height <= 0:
        return 0
    bpp = 3 if color_type == 2 else 4
    stride = width * bpp
    raw = zlib.decompress(b"".join(idat_chunks))

    prev_row = bytearray(stride)
    overlaps = 0
    idx = 0
    for _ in range(height):
        flt = raw[idx]
        idx += 1
        row = bytearray(raw[idx : idx + stride])
        idx += stride
        if flt == 1:  # Sub
            for i in range(bpp, stride):
                row[i] = (row[i] + row[i - bpp]) & 0xFF
        elif flt == 2:  # Up
            for i in range(stride):
                row[i] = (row[i] + prev_row[i]) & 0xFF
        elif flt == 3:  # Average
            for i in range(stride):
                left = row[i - bpp] if i >= bpp else 0
                row[i] = (row[i] + ((left + prev_row[i]) >> 1)) & 0xFF
        elif flt == 4:  # Paeth
            for i in range(stride):
                left = row[i - bpp] if i >= bpp else 0
                up = prev_row[i]
                up_left = prev_row[i - bpp] if i >= bpp else 0
                row[i] = (row[i] + _paeth(left, up, up_left)) & 0xFF
        for px in range(0, stride, bpp):
            if row[px] < threshold:
                overlaps += 1
        prev_row = row
    return overlaps


def _check_same_color_pixel_overlap(
    cricut_path: Path, root: ET.Element, width_mm: float, height_mm: float
) -> list[str]:
    """Verify no two `<path>` elements of the same color overlap physically."""
    errors: list[str] = []
    by_color: dict[str, list[tuple[str, str]]] = {}
    for elem in root.iter():
        if _local_tag(elem.tag) == "path":
            d = elem.attrib.get("d", "").strip()
            fill = elem.attrib.get("fill", "").strip().upper()
            fr = elem.attrib.get("fill-rule", "evenodd")
            if d and fill:
                by_color.setdefault(fill, []).append((d, fr))

    for fill_hex, paths in by_color.items():
        if len(paths) < 2:
            continue
        body = [
            f'  <rect x="0" y="0" width="{width_mm:.2f}" height="{height_mm:.2f}" fill="#FFFFFF"/>'
        ]
        for d, fr in paths:
            body.append(
                f'  <path fill="#000000" fill-opacity="0.5" fill-rule="{fr}" stroke="none" d="{d}"/>'
            )
        probe_svg = build_svg_document(width_mm, height_mm, body)
        # Render at ~4 px/mm (capped at 1200 px max dimension) for fast exact check
        scale_w = min(1200, max(160, int(round(width_mm * 4.0))))
        proc = subprocess.run(
            [RSVG_CONVERT_BIN, "-w", str(scale_w), "-b", "#FFFFFF", "-f", "png"],
            input=probe_svg.encode("utf-8"),
            capture_output=True,
            check=True,
        )
        overlap_px = _count_dark_overlap_pixels_png(proc.stdout, threshold=96)
        if overlap_px > 0:
            errors.append(
                f"Same-color path overlap ({overlap_px} px) in svg_cricut/{cricut_path.name} for fill {fill_hex}"
            )
    return errors


def verify_phase_1(cfg: dict[str, Any]) -> list[str]:
    """Run all blocking Phase 1 validations and return a list of error messages."""
    errors: list[str] = []
    out_dir = PROJECT_ROOT / "output"
    editable_dir = out_dir / "svg_editable"
    cricut_dir = out_dir / "svg_cricut"
    preview_dir = out_dir / "preview"

    allowed_vinyl_hexes = {
        str(cfg["palette"][ck]["hex"]).upper() for ck in VINYL_COLOR_KEYS
    }

    # 1. Complete file existence
    for item in cfg["vinyl_items"]:
        fname = str(item["filename"])
        for folder in (editable_dir, cricut_dir):
            fpath = folder / fname
            if not fpath.is_file() or fpath.stat().st_size == 0:
                errors.append(f"Missing or empty SVG file: {fpath}")

    excluded_prefixes = {
        str(it["id"]).split("_", 1)[0]
        for it in cfg["vinyl_items"]
        if not it.get("include_in_cricut_sheet", True)
    }

    sheet_specs = [
        ("corte_rojo.svg", str(cfg["palette"]["vinyl_red_matte"]["hex"]).upper(), 3),
        ("corte_blanco.svg", str(cfg["palette"]["vinyl_white_matte"]["hex"]).upper(), 6),
        ("corte_amarillo_maiz.svg", str(cfg["palette"]["vinyl_maize_yellow_matte"]["hex"]).upper(), 12),
    ]
    sheet_names = [s[0] for s in sheet_specs]
    for sname in sheet_names + ["README_CRICUT.md"]:
        spath = cricut_dir / sname
        if not spath.is_file() or spath.stat().st_size == 0:
            errors.append(f"Missing or empty Cricut output file: {spath}")

    preview_files = [
        "plano_general_4_paneles.svg",
        "plano_general_4_paneles.png",
        "catalogo_siluetas.svg",
        "catalogo_siluetas.png",
        "nesting_cricut_preview.svg",
        "nesting_cricut_preview.png",
        "preview_taller_carlos.html",
    ]
    for pfile in preview_files:
        ppath = preview_dir / pfile
        if not ppath.is_file() or ppath.stat().st_size == 0:
            errors.append(f"Missing or empty preview file: {ppath}")
        elif pfile.endswith(".png"):
            header = ppath.read_bytes()[:8]
            if header != b"\x89PNG\r\n\x1a\n":
                errors.append(f"Invalid PNG signature in {ppath}")

    if errors:
        return errors

    # 2. Physical 1:1 scale & valid XML for all 16 individual SVGs
    for item in cfg["vinyl_items"]:
        fname = str(item["filename"])
        exp_w = float(item["width_mm"])
        exp_h = float(item["height_mm"])
        for folder_name, folder in (("svg_editable", editable_dir), ("svg_cricut", cricut_dir)):
            fpath = folder / fname
            try:
                root = ET.parse(fpath).getroot()
            except ET.ParseError as exc:
                errors.append(f"XML parse error in {folder_name}/{fname}: {exc}")
                continue
            w_mm = _parse_mm_attr(root.attrib.get("width"))
            h_mm = _parse_mm_attr(root.attrib.get("height"))
            if w_mm is None or h_mm is None:
                errors.append(f"{folder_name}/{fname} missing mm units in width/height")
                continue
            if abs(w_mm - exp_w) > 0.2 or abs(h_mm - exp_h) > 0.2:
                errors.append(
                    f"{folder_name}/{fname} dimensions {w_mm:.2f}x{h_mm:.2f}mm "
                    f"do not match config {exp_w:.2f}x{exp_h:.2f}mm"
                )
            vb = root.attrib.get("viewBox", "").split()
            if len(vb) != 4 or abs(float(vb[2]) - exp_w) > 0.2 or abs(float(vb[3]) - exp_h) > 0.2:
                errors.append(f"{folder_name}/{fname} invalid viewBox: {root.attrib.get('viewBox')!r}")

    # 3. Cricut purity across EVERY SVG in output/svg_cricut/ + same-color pixel overlap check
    all_cricut_svgs = sorted(cricut_dir.glob("*.svg"))
    for cpath in all_cricut_svgs:
        try:
            root = ET.parse(cpath).getroot()
        except ET.ParseError as exc:
            errors.append(f"XML parse error in svg_cricut/{cpath.name}: {exc}")
            continue

        path_count = 0
        for elem in root.iter():
            tag = _local_tag(elem.tag)
            if tag in FORBIDDEN_CRICUT_TAGS:
                errors.append(f"Forbidden tag <{tag}> found in svg_cricut/{cpath.name}")
            stroke = elem.attrib.get("stroke")
            if stroke is not None and stroke.strip().lower() not in ("", "none"):
                errors.append(
                    f"Active stroke={stroke!r} found in svg_cricut/{cpath.name}"
                )
            if tag == "path":
                d = elem.attrib.get("d", "").strip()
                if d:
                    path_count += 1
                    fill = elem.attrib.get("fill", "").strip().upper()
                    if fill not in allowed_vinyl_hexes:
                        errors.append(
                            f"Non-palette fill {fill!r} found in svg_cricut/{cpath.name}"
                        )

        if path_count == 0:
            errors.append(f"No non-empty <path> elements in svg_cricut/{cpath.name}")

        w_mm = _parse_mm_attr(root.attrib.get("width")) or 0.0
        h_mm = _parse_mm_attr(root.attrib.get("height")) or 0.0
        bbox = _svg_paths_bbox(root)
        if bbox is not None:
            bx0, by0, bx1, by1 = bbox
            tol = 1.5
            if bx0 < -tol or by0 < -tol or bx1 > w_mm + tol or by1 > h_mm + tol:
                errors.append(
                    f"Geometry out of canvas bounds in svg_cricut/{cpath.name}: "
                    f"bbox=({bx0:.2f},{by0:.2f},{bx1:.2f},{by1:.2f}) vs canvas={w_mm:.2f}x{h_mm:.2f}mm"
                )

        if cpath.name not in sheet_names:
            errors.extend(_check_same_color_pixel_overlap(cpath, root, w_mm, h_mm))

    # 4. All 3 tricolor Cricut sheets: machine limits, exact tight-bbox match, single color,
    #    expected sub-piece counts, zero collisions, and >= 6.0 mm clearance.
    safe_w = float(cfg["cricut"]["safe_nesting_width_mm"])
    for sname, expected_hex, min_groups in sheet_specs:
        spath = cricut_dir / sname
        root = ET.parse(spath).getroot()
        w_mm = _parse_mm_attr(root.attrib.get("width")) or 9999.0
        h_mm = _parse_mm_attr(root.attrib.get("height")) or 9999.0

        if w_mm > safe_w + 0.01:
            errors.append(
                f"{sname} width {w_mm:.2f}mm exceeds Cricut safe limit {safe_w:.2f}mm"
            )
        if h_mm > 1420.0 + 0.01:
            errors.append(
                f"{sname} height {h_mm:.2f}mm exceeds Cricut limit 1420.00mm"
            )

        # Exact tight-bbox check (±0.05 mm origin, ±0.1 mm width/height)
        gbbox = _svg_paths_bbox(root)
        if gbbox is None:
            errors.append(f"{sname} has empty geometry")
        else:
            gx0, gy0, gx1, gy1 = gbbox
            if abs(gx0) > 0.05 or abs(gy0) > 0.05:
                errors.append(
                    f"{sname} tight bbox does not start at (0,0): ({gx0:.3f}, {gy0:.3f})"
                )
            if abs((gx1 - gx0) - w_mm) > 0.1 or abs((gy1 - gy0) - h_mm) > 0.1:
                errors.append(
                    f"{sname} width/height {w_mm:.2f}x{h_mm:.2f}mm disagrees with tight bbox "
                    f"{gx1 - gx0:.2f}x{gy1 - gy0:.2f}mm (>0.1mm)"
                )

        # Single exact color check across sheet
        for elem in root.iter():
            if _local_tag(elem.tag) == "path":
                fhex = elem.attrib.get("fill", "").strip().upper()
                if fhex != expected_hex:
                    errors.append(
                        f"{sname} contains wrong color {fhex}, expected {expected_hex}"
                    )

        # Sub-piece count, zero collisions, and >= 6.0 mm scissor gap
        nested_boxes: list[tuple[str, tuple[float, float, float, float]]] = []
        for g in root.findall(f"{{{SVG_NS}}}g"):
            gid = g.attrib.get("id", "unknown")
            # Confirm excluded on-demand items are NOT inside initial cutting sheets
            sub_id = gid[len("nested_") :] if gid.startswith("nested_") else gid
            sub_prefix = sub_id.split("_", 1)[0]
            if sub_prefix in excluded_prefixes:
                errors.append(
                    f"Deferred item group '{gid}' should NOT be present in initial cut sheet {sname}"
                )
            bbox = _svg_paths_bbox(g)
            if bbox is None:
                errors.append(f"Empty nested group {gid} in {sname}")
                continue
            nested_boxes.append((gid, bbox))

        if len(nested_boxes) < min_groups:
            errors.append(
                f"{sname} has {len(nested_boxes)} nested groups, expected >= {min_groups}"
            )

        for i in range(len(nested_boxes)):
            for j in range(i + 1, len(nested_boxes)):
                ga, ba = nested_boxes[i]
                gb, bb = nested_boxes[j]
                if _rects_overlap(ba, bb):
                    errors.append(f"Nested collision in {sname} between {ga} and {gb}")
                else:
                    dist = _rect_distance(ba, bb)
                    if dist < 6.0 - 1e-3:
                        errors.append(
                            f"Insufficient nesting gap ({dist:.2f}mm < 6.0mm) in {sname} between {ga} and {gb}"
                        )

    # 5. Panel bounds, corner exclusion zones, and zero collisions
    panel_w = float(cfg["panels"]["width_mm"])
    panel_h = float(cfg["panels"]["height_mm"])
    inset_x = float(cfg["panels"]["wall_holes"]["inset_x_mm"])
    inset_y = float(cfg["panels"]["wall_holes"]["inset_y_mm"])
    hole_centers = [
        (inset_x, inset_y),
        (panel_w - inset_x, inset_y),
        (inset_x, panel_h - inset_y),
        (panel_w - inset_x, panel_h - inset_y),
    ]

    vinyl_by_panel: dict[str, list[tuple[str, tuple[float, float, float, float]]]] = {}
    hw_by_panel: dict[str, list[tuple[str, tuple[float, float, float, float]]]] = {}

    for item in cfg["vinyl_items"]:
        pid = str(item["panel_id"])
        rect = (
            float(item["x_mm"]),
            float(item["y_mm"]),
            float(item["x_mm"]) + float(item["width_mm"]),
            float(item["y_mm"]) + float(item["height_mm"]),
        )
        vinyl_by_panel.setdefault(pid, []).append((str(item["id"]), rect))

    for hw in cfg["hardware_placement"]:
        pid = str(hw["panel_id"])
        rect = (
            float(hw["x_mm"]),
            float(hw["y_mm"]),
            float(hw["x_mm"]) + float(hw["width_mm"]),
            float(hw["y_mm"]) + float(hw["height_mm"]),
        )
        hw_by_panel.setdefault(pid, []).append((str(hw["id"]), rect))

    yeabett_over_top = bool(
        cfg.get("parameterized_accessories", {})
        .get("yeabett_drill_holder", {})
        .get("mounts_over_top_wall_screws", False)
    )

    for group_name, by_panel in (("vinyl", vinyl_by_panel), ("hardware", hw_by_panel)):
        for pid, entries in by_panel.items():
            for eid, rect in entries:
                if rect[0] < -0.01 or rect[1] < -0.01 or rect[2] > panel_w + 0.01 or rect[3] > panel_h + 0.01:
                    errors.append(
                        f"{group_name} '{eid}' on {pid} exceeds panel bounds [0..{panel_w}]x[0..{panel_h}]: {rect}"
                    )
                for hcx, hcy in hole_centers:
                    if (
                        group_name == "hardware"
                        and eid == "hw_yeabett_drills"
                        and yeabett_over_top
                        and hcy < panel_h / 2.0
                    ):
                        continue
                    dist = _point_to_rect_distance(hcx, hcy, rect)
                    if dist < 18.0 - 1e-6:
                        errors.append(
                            f"{group_name} '{eid}' on {pid} invades corner screw cap ({hcx},{hcy}): dist={dist:.2f}mm < 18mm"
                        )
            for i in range(len(entries)):
                for j in range(i + 1, len(entries)):
                    id_a, rect_a = entries[i]
                    id_b, rect_b = entries[j]
                    if _rects_overlap(rect_a, rect_b):
                        errors.append(
                            f"Overlap between {group_name} '{id_a}' and '{id_b}' on {pid}"
                        )

    # 6. Dynamic MoKo box re-parameterization test (125 mm -> 145 mm => width 135 -> 155 mm)
    with DEFAULT_CONFIG_PATH.open("r", encoding="utf-8") as fh:
        raw_cfg = json.load(fh)
    mutated_raw = copy.deepcopy(raw_cfg)
    mutated_raw["parameterized_accessories"]["moko_magnetic_box"]["width_mm"] = 145.0
    mutated_cfg = resolve_dynamic_config(mutated_raw)
    moko_cfg_m = mutated_cfg["parameterized_accessories"]["moko_magnetic_box"]
    expected_moko_vinyl_w = 145.0 + 2.0 * float(moko_cfg_m["topper_side_extension_mm"])
    moko_item = next(
        it for it in mutated_cfg["vinyl_items"] if it["id"] == "05_fondo_caja_moko"
    )
    moko_hw = next(
        hw for hw in mutated_cfg["hardware_placement"] if hw["id"] == "hw_moko_box"
    )
    expected_center_x = float(
        moko_cfg_m.get(
            "placement_center_x_mm", float(mutated_cfg["panels"]["width_mm"]) / 2.0
        )
    )
    expected_hw_x = expected_center_x - 145.0 / 2.0
    if abs(float(moko_item["width_mm"]) - expected_moko_vinyl_w) > 0.05:
        errors.append(
            f"MoKo re-parameterization failed: expected vinyl kit width {expected_moko_vinyl_w:.1f}mm, got {moko_item['width_mm']}"
        )
    if abs(float(moko_hw["x_mm"]) - expected_hw_x) > 0.05:
        errors.append(
            f"MoKo re-parameterization failed: expected hw x_mm {expected_hw_x:.1f}mm, got {moko_hw['x_mm']}"
        )
    ed_svg, cr_svg = build_item_svgs(moko_item, mutated_cfg)
    for label, svg_txt in (("editable", ed_svg), ("cricut", cr_svg)):
        r = ET.fromstring(svg_txt)
        rw = _parse_mm_attr(r.attrib.get("width")) or 0.0
        if abs(rw - expected_moko_vinyl_w) > 0.05:
            errors.append(
                f"MoKo re-parameterization {label} SVG width expected {expected_moko_vinyl_w:.2f}mm, got {rw:.2f}mm"
            )

    return errors


def verify_phase_2(cfg: dict[str, Any]) -> list[str]:
    """Run all blocking Phase 2 validations (figures, XeLaTeX build, PNG audit, MoKo test)."""
    errors: list[str] = []
    figures_dir = PROJECT_ROOT / "manual" / "figures"
    out_manual_dir = PROJECT_ROOT / "output" / "manual"
    tex_path = PROJECT_ROOT / "manual" / "el_taller_de_carlos_manual.tex"
    manual_pdf = out_manual_dir / "EL_TALLER_DE_CARLOS_Manual.pdf"
    log_path = out_manual_dir / "EL_TALLER_DE_CARLOS_Manual.log"

    # 1. All 4 vector PDF diagrams exist, valid PDF header, > 2 KB
    required_figs = [
        "fig_01_plano_general.pdf",
        "fig_02_cotas_taladrado.pdf",
        "fig_03_montaje_mesa_secciones.pdf",
        "fig_04_colgado_pared_separadores.pdf",
    ]
    for fig_name in required_figs:
        fpath = figures_dir / fig_name
        if not fpath.is_file():
            errors.append(f"Missing Phase 2 PDF diagram: {fpath}")
        else:
            size = fpath.stat().st_size
            if size <= 2048:
                errors.append(f"PDF diagram too small ({size} bytes <= 2048): {fpath}")
            if not fpath.read_bytes()[:5] == b"%PDF-":
                errors.append(f"Invalid PDF header in diagram: {fpath}")

    # 2. All 3 separated PDFs (7p Manual, 1p Vale cardstock, 2p Brother B&W Stickers)
    brother_pdf_name = str(cfg["sticker_sheet_brother"]["output_pdf"])
    pdf_jobs = [
        ("EL_TALLER_DE_CARLOS_Manual.pdf", "EL_TALLER_DE_CARLOS_Manual.log", 7),
        ("VALE_SILUETAS_CARLOS_A4.pdf", "VALE_SILUETAS_CARLOS_A4.log", 1),
        (brother_pdf_name, f"{Path(brother_pdf_name).stem}.log", 2),
    ]
    if not tex_path.is_file() or tex_path.stat().st_size == 0:
        errors.append(f"Missing or empty LaTeX source: {tex_path}")

    page_count = 0
    for pdf_name, log_name, exp_pages in pdf_jobs:
        ppath = out_manual_dir / pdf_name
        lpath = out_manual_dir / log_name
        if not ppath.is_file() or ppath.stat().st_size < 10_000:
            errors.append(f"Missing or unexpectedly small PDF: {ppath}")
        elif ppath.read_bytes()[:5] != b"%PDF-":
            errors.append(f"Invalid PDF signature in: {ppath}")

        if not lpath.is_file():
            errors.append(f"Missing XeLaTeX log: {lpath}")
            continue
        log_txt = lpath.read_text(encoding="utf-8", errors="replace")
        for line in log_txt.splitlines():
            if line.startswith("! "):
                errors.append(f"XeLaTeX error in {log_name}: {line}")
            if "There were undefined references" in line or (
                "Reference `" in line and "undefined" in line
            ):
                errors.append(f"Unresolved reference in {log_name}: {line}")
            m_ov = re.search(r"Overfull \\[hv]box \(([0-9.]+)pt too (?:wide|high)\)", line)
            if m_ov and float(m_ov.group(1)) > 4.0:
                errors.append(f"Significant LaTeX box overflow in {log_name}: {line.strip()}")

        m_pages = re.search(r"Output written on .*?\((\d+)\s+pages?", log_txt, re.DOTALL)
        if not m_pages:
            errors.append(f"Could not determine PDF page count from {log_name}")
        else:
            got_p = int(m_pages.group(1))
            if pdf_name == "EL_TALLER_DE_CARLOS_Manual.pdf":
                page_count = got_p
            if got_p != exp_pages:
                errors.append(
                    f"{pdf_name} page count is {got_p}, expected exactly {exp_pages}"
                )

    # 3. Rendered audit PNGs exist for manual (8 pages) and Brother sticker sheet (1 page)
    png_files = sorted(out_manual_dir.glob("page_*.png"))
    if not png_files:
        errors.append(f"No rendered audit PNG pages found in {out_manual_dir}")
    else:
        if page_count and len(png_files) != page_count:
            errors.append(
                f"Rendered PNG count ({len(png_files)}) != Manual PDF page count ({page_count})"
            )
        for ppng in png_files:
            if ppng.stat().st_size < 10_000:
                errors.append(f"Rendered page PNG suspiciously small: {ppng}")
            if ppng.read_bytes()[:8] != b"\x89PNG\r\n\x1a\n":
                errors.append(f"Invalid PNG signature in {ppng}")

    for b_idx in (1, 2):
        brother_png = out_manual_dir / f"pegatinas_brother_page_0{b_idx}.png"
        if not brother_png.is_file() or brother_png.stat().st_size < 10_000:
            errors.append(f"Missing or small Brother sticker audit PNG: {brother_png}")
        elif brother_png.read_bytes()[:8] != b"\x89PNG\r\n\x1a\n":
            errors.append(f"Invalid PNG signature in {brother_png}")

    # 4. Dynamic MoKo re-parameterization test on LaTeX builder (125 -> 145 mm)
    with DEFAULT_CONFIG_PATH.open("r", encoding="utf-8") as fh:
        raw_cfg = json.load(fh)
    mutated_raw = copy.deepcopy(raw_cfg)
    mutated_raw["parameterized_accessories"]["moko_magnetic_box"]["width_mm"] = 145.0
    mutated_cfg = resolve_dynamic_config(mutated_raw)
    mutated_tex = build_latex_source(mutated_cfg)
    if "145 $\\times$ 120 MM" not in mutated_tex or "14,5 $\\times$ 12 cm" not in mutated_tex:
        errors.append(
            "Phase 2 LaTeX re-parameterization test failed: MoKo width 145 mm did not propagate dynamically"
        )

    return errors


def verify_phase_3(cfg: dict[str, Any]) -> list[str]:
    """Run all blocking Phase 3 validations (static web app, CNAME, QR in PDF, future tool test, JS check)."""
    errors: list[str] = []
    web_dir = PROJECT_ROOT / "output" / "web"
    expected_domain = str(cfg["project"].get("web_domain", "taller.kidux.org")).strip()
    expected_url = str(cfg["project"].get("web_url", f"https://{expected_domain}")).strip()

    # 1. Static files existence + CNAME exact content
    required_files = [
        web_dir / "index.html",
        web_dir / "styles.css",
        web_dir / "app.js",
        web_dir / "data" / "catalog_bundle.js",
        web_dir / "data" / "catalog.json",
        web_dir / "CNAME",
        web_dir / ".nojekyll",
        web_dir / "README_DEPLOY.md",
    ]
    for fpath in required_files:
        if not fpath.is_file():
            errors.append(f"Missing Phase 3 web file: {fpath}")
        elif fpath.name != ".nojekyll" and fpath.stat().st_size == 0:
            errors.append(f"Empty Phase 3 web file: {fpath}")

    if errors:
        return errors

    cname_text = (web_dir / "CNAME").read_text(encoding="utf-8").strip()
    if cname_text != expected_domain:
        errors.append(f"output/web/CNAME is {cname_text!r}, expected {expected_domain!r}")

    # Standalone SVGs in assets/svg/
    for item in cfg["vinyl_items"]:
        svg_copy = web_dir / "assets" / "svg" / str(item["filename"])
        if not svg_copy.is_file() or svg_copy.stat().st_size == 0:
            errors.append(f"Missing web asset SVG: {svg_copy}")

    # 2. Manual LaTeX integration of taller.kidux.org + QR + exact 7 pages (Vale is standalone PDF)
    tex_path = PROJECT_ROOT / "manual" / "el_taller_de_carlos_manual.tex"
    vale_tex_path = PROJECT_ROOT / "manual" / "vale_siluetas_carlos_a4.tex"
    log_path = PROJECT_ROOT / "output" / "manual" / "EL_TALLER_DE_CARLOS_Manual.log"
    if not tex_path.is_file():
        errors.append(f"Missing LaTeX source for Phase 3 QR check: {tex_path}")
    else:
        tex_txt = tex_path.read_text(encoding="utf-8")
        if r"\usepackage{qrcode}" not in tex_txt:
            errors.append("LaTeX manual missing \\usepackage{qrcode}")
        if expected_domain not in tex_txt or expected_url not in tex_txt:
            errors.append(f"LaTeX manual missing dynamic domain/url ({expected_domain} / {expected_url})")
        if tex_txt.count(r"\qrcode[") < 1:
            errors.append("LaTeX manual expected vector QR code on Page 3")
    if vale_tex_path.is_file():
        vale_txt = vale_tex_path.read_text(encoding="utf-8")
        if vale_txt.count(r"\qrcode[") < 1:
            errors.append("Standalone Vale LaTeX expected vector QR code")

    if log_path.is_file():
        log_txt = log_path.read_text(encoding="utf-8", errors="replace")
        m_pages = re.search(r"Output written on .*?\((\d+)\s+pages?", log_txt, re.DOTALL)
        if not m_pages or int(m_pages.group(1)) != 7:
            got_p = m_pages.group(1) if m_pages else "unknown"
            errors.append(f"Manual PDF expected exactly 7 pages (Págs 1–7, without Vale annex), got {got_p}")

    # 3. 100% relative paths (no /Users/ or root-relative href="/ src="/)
    for fpath in (
        web_dir / "index.html",
        web_dir / "styles.css",
        web_dir / "app.js",
        web_dir / "data" / "catalog_bundle.js",
        web_dir / "data" / "catalog.json",
    ):
        txt = fpath.read_text(encoding="utf-8")
        if "/Users/" in txt:
            errors.append(f"Absolute local path '/Users/' leaked into {fpath}")
        if fpath.name == "index.html":
            if re.search(r'(?:href|src)="/', txt):
                errors.append("Root-relative path found in output/web/index.html (must be ./ relative)")
            if 'name="robots"' not in txt or "noindex" not in txt or "nofollow" not in txt:
                errors.append("output/web/index.html missing meta robots noindex, nofollow directive")

    robots_file = web_dir / "robots.txt"
    if not robots_file.is_file():
        errors.append("Missing output/web/robots.txt anti-crawler file")
    else:
        rtxt = robots_file.read_text(encoding="utf-8")
        if "User-agent: *" not in rtxt or "Disallow: /" not in rtxt or "GPTBot" not in rtxt:
            errors.append("output/web/robots.txt missing Disallow: / or AI crawler rules")

    # 4. Dynamic catalog sync check (all 16 vinyls + hardware + zalati + split sub-labels)
    catalog_data = json.loads((web_dir / "data" / "catalog.json").read_text(encoding="utf-8"))
    cat_vinyl_by_id = {v["id"]: v for v in catalog_data.get("vinyl_items", [])}
    for item in cfg["vinyl_items"]:
        iid = str(item["id"])
        if iid not in cat_vinyl_by_id:
            errors.append(f"Vinyl item {iid} missing from output/web/data/catalog.json")
            continue
        cv = cat_vinyl_by_id[iid]
        if abs(float(cv["width_mm"]) - float(item["width_mm"])) > 0.1 or abs(
            float(cv["height_mm"]) - float(item["height_mm"])
        ) > 0.1:
            errors.append(f"Catalog dimension mismatch for {iid}")
        if "<path" not in cv.get("svg_inner", ""):
            errors.append(f"Catalog entry {iid} has empty vector SVG paths")
        if cv.get("status") not in ("preinstalled", "initial_pack", "on_demand"):
            errors.append(f"Invalid status {cv.get('status')!r} for {iid}")

    cat_hw_ids = {h["id"] for h in catalog_data.get("hardware_items", [])}
    for hw in cfg["hardware_placement"]:
        if str(hw["id"]) not in cat_hw_ids:
            errors.append(f"Hardware {hw['id']} missing from web catalog")
    if "hw_zalati_magnet" not in cat_hw_ids:
        errors.append("Zalati magnets (hw_zalati_magnet) missing from web catalog")

    sub_parents = [s["parent_id"] for s in catalog_data.get("sublabel_items", [])]
    if sub_parents.count("04_leyenda_destornilladores") != 6:
        errors.append("Expected 6 split sub-labels for 04_leyenda_destornilladores")
    if sub_parents.count("05_fondo_caja_moko") != 3:
        errors.append("Expected 3 split sub-zones for 05_fondo_caja_moko")
    if sub_parents.count("12_etiquetas_brocas") != 3:
        errors.append("Expected 3 split sub-labels for 12_etiquetas_brocas")

    # 5. In-memory future tool extensibility test (`99_herramienta_futura`)
    mutated = copy.deepcopy(cfg)
    mutated["vinyl_items"].append(
        {
            "id": "99_herramienta_futura",
            "filename": "99_herramienta_futura.svg",
            "name": "Llave Dinamométrica Futura",
            "color_key": "vinyl_maize_yellow_matte",
            "preinstalled": False,
            "include_in_initial_cut": False,
            "is_new": True,
            "panel_id": "panel_4",
            "x_mm": 60.0,
            "y_mm": 120.0,
            "width_mm": 95.0,
            "height_mm": 240.0,
        }
    )
    future_cat = build_web_catalog_data(mutated, {})
    fut_entry = next((v for v in future_cat["vinyl_items"] if v["id"] == "99_herramienta_futura"), None)
    if fut_entry is None:
        errors.append("Extensibility test failed: 99_herramienta_futura not picked up automatically")
    else:
        if not fut_entry.get("is_new") or fut_entry.get("status") != "on_demand":
            errors.append(f"Extensibility test bad flags on 99_herramienta_futura: {fut_entry}")
        if "<path" not in fut_entry.get("svg_inner", ""):
            errors.append("Extensibility test missing fallback SVG path for 99_herramienta_futura")

    # 6. JS syntax validation with /opt/homebrew/bin/node --check
    node_bin = Path("/opt/homebrew/bin/node")
    if node_bin.is_file():
        for js_file in (web_dir / "app.js", web_dir / "data" / "catalog_bundle.js"):
            proc = subprocess.run(
                [str(node_bin), "--check", str(js_file)],
                capture_output=True,
                text=True,
            )
            if proc.returncode != 0:
                errors.append(f"JS syntax error in {js_file.name}: {proc.stderr.strip()}")

    return errors


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Verify generated outputs for EL TALLER DE CARLOS."
    )
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--phase", type=int, choices=[1, 2, 3], help="Phase to verify (1, 2, or 3)")
    group.add_argument("--all", action="store_true", help="Verify all phases")
    args = parser.parse_args()

    cfg = load_config()
    all_errors: list[str] = []

    if args.all or args.phase == 1:
        p1_errors = verify_phase_1(cfg)
        if p1_errors:
            print(f"[FASE 1] FALLÓ con {len(p1_errors)} error(es):")
            for err in p1_errors:
                print(f"  - {err}")
        else:
            n_items = len(cfg["vinyl_items"])
            print(
                f"[FASE 1] OK — 0 errores ({n_items} SVGs editables + {n_items} SVGs Cricut tricolor "
                "+ 3 hojas Smart Vinyl tight-bbox + vistas previas + cero solapes por color + test MoKo)"
            )
        all_errors.extend(p1_errors)

    if args.all or args.phase == 2:
        p2_errors = verify_phase_2(cfg)
        if p2_errors:
            print(f"[FASE 2] FALLÓ con {len(p2_errors)} error(es):")
            for err in p2_errors:
                print(f"  - {err}")
        else:
            print("[FASE 2] OK — 0 errores (4 figuras PDF + Manual 7p + Vale 1p + Brother 2p + PNGs + test MoKo)")
        all_errors.extend(p2_errors)

    if args.all or args.phase == 3:
        p3_errors = verify_phase_3(cfg)
        if p3_errors:
            print(f"[FASE 3] FALLÓ con {len(p3_errors)} error(es):")
            for err in p3_errors:
                print(f"  - {err}")
        else:
            domain = cfg["project"].get("web_domain", "taller.kidux.org")
            print(
                f"[FASE 3] OK — 0 errores (web estática {domain} + CNAME + rutas relativas "
                "+ QR en manual 7 págs y Vale + MoKo 3-zonas + test herramienta futura + node --check)"
            )
        all_errors.extend(p3_errors)

    return 1 if all_errors else 0


if __name__ == "__main__":
    sys.exit(main())
