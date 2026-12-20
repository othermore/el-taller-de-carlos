"""Tricolor Cricut Maker 3 Smart Vinyl nesting engine and exact-scale manifest.

Decomposes all 16 editable/Cricut pieces by real vinyl color (`#D62828` Rojo
Mate, `#F4F4F0` Blanco Mate, `#F4B41A` Amarillo Maíz Mate) into tight-cropped
sub-pieces, keeps nearby same-color elements (`<= 45.0 mm`) grouped in their
exact relative spacing, splits widely separated same-color elements (`> 45.0 mm`,
such as PLANO and TORX in item 04), and packs all three Smart Vinyl cutting
sheets (`width <= 290.0 mm`, `length <= 1420.0 mm`) with straight scissor
channels (`>= 10.0 mm`).

Each output sheet (`corte_rojo.svg`, `corte_blanco.svg`, `corte_amarillo_maiz.svg`)
is cropped strictly to the global tight bounding box of its `<path>` geometry
starting at `(0, 0)`, ensuring 0.01 cm scale agreement with Cricut Design Space.
"""

from __future__ import annotations

import math
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape as xml_escape

from svg_primitives import (
    COLOR_KEY_TO_SLUG,
    SVG_NS,
    VINYL_COLOR_KEYS,
    build_svg_document,
    path_d_bbox,
    rotate_90_cw_and_translate_path_d,
    snap_fill_to_vinyl_palette,
    svg_tight_bbox,
    translate_path_d,
)

CLUSTER_MERGE_GAP_MM = 45.0


@dataclass
class ColorSubpiece:
    """Normalized tight-cropped monochrome sub-piece ready for Cricut nesting."""

    sub_id: str
    item_id: str
    filename: str
    name: str
    badge_code: str
    color_key: str
    fill_hex: str
    width_mm: float
    height_mm: float
    paths: list[tuple[str, str]]  # normalized (d_mm, fill_rule) in [0..w]x[0..h]


@dataclass
class NestedPlacement:
    """Placed sub-piece inside a tight-cropped Cricut cutting sheet."""

    sub_id: str
    item_id: str
    filename: str
    name: str
    badge_code: str
    color_key: str
    fill_hex: str
    orig_w_mm: float
    orig_h_mm: float
    rotated_90: bool
    x_mm: float
    y_mm: float
    placed_w_mm: float
    placed_h_mm: float
    paths: list[tuple[str, str]]  # final transformed (d_mm, fill_rule) in sheet coords


@dataclass
class _ShelfColumn:
    x: float
    width: float
    used_h: float
    entries: list[tuple[ColorSubpiece, float, float, float, bool]] = field(
        default_factory=list
    )


@dataclass
class _Shelf:
    y: float
    height: float
    used_w: float = 0.0
    columns: list[_ShelfColumn] = field(default_factory=list)


def _rect_distance(
    a: tuple[float, float, float, float],
    b: tuple[float, float, float, float],
) -> float:
    dx = max(0.0, b[0] - a[2], a[0] - b[2])
    dy = max(0.0, b[1] - a[3], a[1] - b[3])
    return math.hypot(dx, dy)


def _union_bbox(
    boxes: list[tuple[float, float, float, float]],
) -> tuple[float, float, float, float]:
    return (
        min(b[0] for b in boxes),
        min(b[1] for b in boxes),
        max(b[2] for b in boxes),
        max(b[3] for b in boxes),
    )


def _cluster_paths_by_proximity(
    entries: list[tuple[str, str, tuple[float, float, float, float]]],
    max_gap_mm: float = CLUSTER_MERGE_GAP_MM,
) -> list[list[tuple[str, str, tuple[float, float, float, float]]]]:
    """Group `(d, fill_rule, bbox)` entries into connected components within `max_gap_mm`."""
    n = len(entries)
    if n <= 1:
        return [entries] if entries else []

    visited = [False] * n
    clusters: list[list[tuple[str, str, tuple[float, float, float, float]]]] = []

    for i in range(n):
        if visited[i]:
            continue
        queue = [i]
        visited[i] = True
        comp: list[tuple[str, str, tuple[float, float, float, float]]] = []
        while queue:
            cur = queue.pop(0)
            comp.append(entries[cur])
            for j in range(n):
                if not visited[j]:
                    if _rect_distance(entries[cur][2], entries[j][2]) <= max_gap_mm:
                        visited[j] = True
                        queue.append(j)
        clusters.append(comp)

    # Deterministic spatial order (left-to-right, then top-to-bottom)
    clusters.sort(key=lambda c: (_union_bbox([e[2] for e in c])[0], _union_bbox([e[2] for e in c])[1]))
    return clusters


def _subpiece_label_and_id(
    item: dict[str, Any],
    color_key: str,
    cluster_idx: int,
    total_clusters: int,
    total_colors: int,
) -> tuple[str, str, str]:
    """Return `(sub_id, badge_code, display_name)` for a decomposed sub-piece."""
    item_id = str(item["id"])
    num = item_id.split("_", 1)[0]
    slug = COLOR_KEY_TO_SLUG[color_key]
    base_name = str(item["name"])

    if item_id == "04_leyenda_destornilladores":
        if color_key == "vinyl_red_matte":
            return ("04_ph", "04 PH", "Destornilladores PH1 · PH2")
        if color_key == "vinyl_white_matte":
            return ("04_pz", "04 PZ", "Destornilladores PZ1 · PZ2")
        if total_clusters >= 2:
            if cluster_idx == 0:
                return ("04_plano", "04 PLA", "Destornillador PLANO")
            return ("04_torx", "04 TRX", "Destornillador TORX")
        return ("04_yellow", "04", base_name)

    if item_id == "05_fondo_caja_moko":
        if color_key == "vinyl_white_matte":
            return ("05_moko_etiquetas", "05 TXT", "MoKo 3/3 — LÁPICES y PEQ. HERRAMIENTAS")
        if total_clusters >= 3:
            moko_map = [
                ("05_moko_coronacion", "05 TOP", "MoKo 1/3 — Siluetas Arriba (madera)"),
                ("05_moko_respaldo", "05 MID", "MoKo 2/3 — Siluetas Abajo (plástico 4,5 cm)"),
                ("05_moko_frontal", "05 FRT", "MoKo 3/3 — Marco 1/4+3/4 (bolsillo 7,5 cm)"),
            ]
            return moko_map[min(cluster_idx, 2)]
        return ("05_fondo_caja_moko", "05", base_name)

    if item_id == "12_etiquetas_brocas":
        if color_key == "vinyl_white_matte":
            return ("12_metal", "12 MET", "Etiqueta Brocas METAL")
        if color_key == "vinyl_maize_yellow_matte":
            return ("12_madera", "12 MAD", "Etiqueta Brocas MADERA")
        return ("12_hormigon", "12 HOR", "Etiqueta Brocas HORMIGÓN")

    if item_id == "13_pistola_silicona":
        if color_key == "vinyl_red_matte":
            return ("13_silicona_txt", "13", "Rótulo SILICONA (sobre cartucho)")
        return ("13_pistola_yellow", "13", "Silueta Pistola de Silicona")

    if total_colors == 1 and total_clusters == 1:
        return (item_id, num, base_name)

    if color_key == "vinyl_white_matte":
        short_map = {
            "03": ("03_sierra_txt", "03 TXT", "Texto SIERRA"),
            "09": ("09_cuter_18_txt", "09 18", "Calibre Cúter 18"),
            "10": ("10_cuter_9_txt", "10 9", "Calibre Cúter 9"),
            "11": ("11_flexometro_txt", "11 5M", "Rótulo Flexómetro 5M"),
            "14": ("14_llaves_calibres", "14 CAL", "Calibres Llaves 6-7..14-15"),
            "15": ("15_allen_txt", "15 TXT", "Título ALLEN"),
        }
        if num in short_map:
            return short_map[num]

    suffix = f"_{slug}" + (f"_{cluster_idx + 1}" if total_clusters > 1 else "")
    return (f"{item_id}{suffix}", num, base_name)


def decompose_items_into_color_subpieces(
    cfg: dict[str, Any],
    silhouettes_meta: dict[str, dict[str, Any]],
    only_initial_cut: bool = True,
) -> dict[str, list[ColorSubpiece]]:
    """Split selected items into tight-cropped monochrome sub-pieces per vinyl color.

    When `only_initial_cut` is True, items marked `"include_in_cricut_sheet": false`
    in `config.json` are excluded from the initial Smart Vinyl sheets while their
    individual SVGs remain available in `output/svg_cricut/` for future on-demand cutting.
    """
    by_color: dict[str, list[ColorSubpiece]] = {ck: [] for ck in VINYL_COLOR_KEYS}

    for item in cfg["vinyl_items"]:
        if only_initial_cut and not bool(item.get("include_in_cricut_sheet", True)):
            continue
        item_id = str(item["id"])
        meta = silhouettes_meta[item_id]
        root = ET.fromstring(meta["cricut_svg"])

        color_paths: dict[str, list[tuple[str, str, tuple[float, float, float, float]]]] = {}
        for elem in root.iter(f"{{{SVG_NS}}}path"):
            d = elem.attrib.get("d", "").strip()
            if not d:
                continue
            fill_rule = elem.attrib.get("fill-rule", "evenodd")
            ck, _ = snap_fill_to_vinyl_palette(
                elem.attrib.get("fill"), cfg, fallback_color_key=str(item["color_key"])
            )
            bbox = path_d_bbox(d)
            color_paths.setdefault(ck, []).append((d, fill_rule, bbox))

        total_colors = len(color_paths)
        for ck in VINYL_COLOR_KEYS:
            entries = color_paths.get(ck)
            if not entries:
                continue
            fill_hex = str(cfg["palette"][ck]["hex"])
            if item_id == "05_fondo_caja_moko" and ck == "vinyl_maize_yellow_matte":
                # Split the 3 flat stepped MoKo surfaces cleanly into 3 independent Cricut sub-jobs
                moko = cfg["parameterized_accessories"]["moko_magnetic_box"]
                protrusion = float(moko["topper_protrusion_above_mm"])
                upper_h = float(moko.get("upper_backplate_height_mm", 45.0))
                z1, z2, z3 = [], [], []
                for entry in entries:
                    mid_y = (entry[2][1] + entry[2][3]) / 2.0
                    if mid_y < protrusion + 0.5:
                        z1.append(entry)
                    elif mid_y < protrusion + upper_h + 0.5:
                        z2.append(entry)
                    else:
                        z3.append(entry)
                clusters = [c for c in (z1, z2, z3) if c]
            else:
                clusters = _cluster_paths_by_proximity(entries, CLUSTER_MERGE_GAP_MM)
            for c_idx, cluster in enumerate(clusters):
                bx0, by0, bx1, by1 = _union_bbox([e[2] for e in cluster])
                tight_w = round(bx1 - bx0, 3)
                tight_h = round(by1 - by0, 3)
                norm_paths = [
                    (translate_path_d(d, -bx0, -by0, decimals=3), fr)
                    for d, fr, _ in cluster
                ]
                sub_id, badge, disp_name = _subpiece_label_and_id(
                    item, ck, c_idx, len(clusters), total_colors
                )
                by_color[ck].append(
                    ColorSubpiece(
                        sub_id=sub_id,
                        item_id=item_id,
                        filename=str(item["filename"]),
                        name=disp_name,
                        badge_code=badge,
                        color_key=ck,
                        fill_hex=fill_hex,
                        width_mm=tight_w,
                        height_mm=tight_h,
                        paths=norm_paths,
                    )
                )
    return by_color


def _pack_guillotine_shelves(
    subpieces: list[ColorSubpiece],
    safe_width_mm: float,
    scissor_gap_mm: float,
) -> list[NestedPlacement]:
    """Pack tight-cropped monochrome sub-pieces with straight scissor channels >= gap."""
    prepared: list[tuple[ColorSubpiece, float, float, bool]] = []
    for sp in subpieces:
        ow, oh = sp.width_mm, sp.height_mm
        rot = ow > safe_width_mm + 1e-6
        pw, ph = (oh, ow) if rot else (ow, oh)
        if pw > safe_width_mm + 1e-6:
            raise ValueError(
                f"Sub-piece {sp.sub_id} placed width {pw:.2f} mm exceeds Cricut "
                f"safe nesting width {safe_width_mm:.2f} mm."
            )
        prepared.append((sp, pw, ph, rot))

    # First-Fit Decreasing Height (tie-break by wider first)
    prepared.sort(key=lambda tup: (tup[2], tup[1]), reverse=True)

    shelves: list[_Shelf] = []

    for sp, pw, ph, rot in prepared:
        placed = False

        # 1) Try stacking inside an existing column or spanning trailing columns
        for shelf in shelves:
            for col in shelf.columns:
                if pw <= col.width + 1e-6 and (
                    col.used_h + scissor_gap_mm + ph <= shelf.height + 1e-6
                ):
                    item_y = shelf.y + col.used_h + scissor_gap_mm
                    col.entries.append((sp, item_y, pw, ph, rot))
                    col.used_h += scissor_gap_mm + ph
                    placed = True
                    break
            if placed:
                break

            if len(shelf.columns) >= 2:
                for start_idx in range(len(shelf.columns) - 2, -1, -1):
                    span_cols = shelf.columns[start_idx:]
                    span_x0 = span_cols[0].x
                    span_w = (span_cols[-1].x + span_cols[-1].width) - span_x0
                    max_used_h = max(c.used_h for c in span_cols)
                    if pw <= span_w + 1e-6 and (
                        max_used_h + scissor_gap_mm + ph <= shelf.height + 1e-6
                    ):
                        item_y = shelf.y + max_used_h + scissor_gap_mm
                        span_cols[0].entries.append((sp, item_y, pw, ph, rot))
                        new_h = max_used_h + scissor_gap_mm + ph
                        for c in span_cols:
                            c.used_h = new_h
                        placed = True
                        break
            if placed:
                break
        if placed:
            continue

        # 2) Try adding a new column to an existing shelf
        for shelf in shelves:
            if ph <= shelf.height + 1e-6:
                needed_w = (scissor_gap_mm if shelf.columns else 0.0) + pw
                if shelf.used_w + needed_w <= safe_width_mm + 1e-6:
                    col_x = shelf.used_w + (scissor_gap_mm if shelf.columns else 0.0)
                    new_col = _ShelfColumn(
                        x=col_x,
                        width=pw,
                        used_h=ph,
                        entries=[(sp, shelf.y, pw, ph, rot)],
                    )
                    shelf.columns.append(new_col)
                    shelf.used_w = col_x + pw
                    placed = True
                    break
        if placed:
            continue

        # 3) Open a new horizontal shelf below the previous one
        shelf_y = (
            0.0
            if not shelves
            else shelves[-1].y + shelves[-1].height + scissor_gap_mm
        )
        new_col = _ShelfColumn(
            x=0.0,
            width=pw,
            used_h=ph,
            entries=[(sp, shelf_y, pw, ph, rot)],
        )
        shelves.append(_Shelf(y=shelf_y, height=ph, used_w=pw, columns=[new_col]))

    # Convert to initial placed paths (before final global tight-bbox normalization)
    max_shelf_w = max((s.used_w for s in shelves), default=0.0)
    raw_placements: list[NestedPlacement] = []

    for shelf in shelves:
        # Center narrower shelves nicely within the sheet's active width
        offset_x = max(0.0, (max_shelf_w - shelf.used_w) / 2.0)
        for col in shelf.columns:
            for sp, item_y, pw, ph, rot in col.entries:
                if pw > col.width + 1e-6:
                    span_w = (shelf.columns[-1].x + shelf.columns[-1].width) - col.x
                    col_inner_dx = max(0.0, (span_w - pw) / 2.0)
                else:
                    col_inner_dx = (col.width - pw) / 2.0
                px = offset_x + col.x + col_inner_dx
                py = item_y

                tx_paths: list[tuple[str, str]] = []
                for d, fr in sp.paths:
                    if rot:
                        tx_d = rotate_90_cw_and_translate_path_d(
                            d, orig_height_mm=sp.height_mm, dx_mm=px, dy_mm=py, decimals=3
                        )
                    else:
                        tx_d = translate_path_d(d, px, py, decimals=3)
                    tx_paths.append((tx_d, fr))

                raw_placements.append(
                    NestedPlacement(
                        sub_id=sp.sub_id,
                        item_id=sp.item_id,
                        filename=sp.filename,
                        name=sp.name,
                        badge_code=sp.badge_code,
                        color_key=sp.color_key,
                        fill_hex=sp.fill_hex,
                        orig_w_mm=sp.width_mm,
                        orig_h_mm=sp.height_mm,
                        rotated_90=rot,
                        x_mm=px,
                        y_mm=py,
                        placed_w_mm=pw,
                        placed_h_mm=ph,
                        paths=tx_paths,
                    )
                )

    return raw_placements


def _normalize_and_build_tight_sheet_svg(
    placements: list[NestedPlacement],
) -> tuple[str, float, float, list[NestedPlacement]]:
    """Shift all paths by `(-gx0, -gy0)` so the sheet SVG matches its exact tight bbox."""
    all_boxes = [path_d_bbox(d) for pl in placements for d, _ in pl.paths]
    if not all_boxes:
        return build_svg_document(1.0, 1.0, []), 1.0, 1.0, []

    gx0, gy0, gx1, gy1 = _union_bbox(all_boxes)
    tight_w = round(gx1 - gx0, 2)
    tight_h = round(gy1 - gy0, 2)

    normalized: list[NestedPlacement] = []
    body: list[str] = []

    for pl in placements:
        shifted_paths: list[tuple[str, str]] = []
        sub_boxes: list[tuple[float, float, float, float]] = []
        body.append(f'  <g id="nested_{xml_escape(pl.sub_id)}">')
        for d, fr in pl.paths:
            sd = translate_path_d(d, -gx0, -gy0, decimals=3)
            shifted_paths.append((sd, fr))
            sub_boxes.append(path_d_bbox(sd))
            body.append(
                f'    <path fill="{xml_escape(pl.fill_hex)}" '
                f'fill-rule="{fr}" stroke="none" d="{sd}"/>'
            )
        body.append("  </g>")

        sbx0, sby0, sbx1, sby1 = _union_bbox(sub_boxes)
        normalized.append(
            NestedPlacement(
                sub_id=pl.sub_id,
                item_id=pl.item_id,
                filename=pl.filename,
                name=pl.name,
                badge_code=pl.badge_code,
                color_key=pl.color_key,
                fill_hex=pl.fill_hex,
                orig_w_mm=pl.orig_w_mm,
                orig_h_mm=pl.orig_h_mm,
                rotated_90=pl.rotated_90,
                x_mm=round(sbx0, 3),
                y_mm=round(sby0, 3),
                placed_w_mm=round(sbx1 - sbx0, 3),
                placed_h_mm=round(sby1 - sby0, 3),
                paths=shifted_paths,
            )
        )

    svg_str = build_svg_document(tight_w, tight_h, body)
    return svg_str, tight_w, tight_h, normalized


def generate_cricut_nesting_sheets(
    cfg: dict[str, Any],
    silhouettes_meta: dict[str, dict[str, Any]],
    cricut_dir: Path,
) -> dict[str, Any]:
    """Generate tight-cropped tricolor sheets `corte_rojo.svg`, `corte_blanco.svg`,
    `corte_amarillo_maiz.svg`, and `README_CRICUT.md`.
    """
    cricut_dir.mkdir(parents=True, exist_ok=True)
    cricut_cfg = cfg["cricut"]
    safe_w = float(cricut_cfg["safe_nesting_width_mm"])
    roll_len = float(cricut_cfg["roll_length_mm"])
    # Use >= 12.0 mm clean scissor channels so cut lines and preview pills never crowd glyphs
    scissor_gap = max(float(cricut_cfg["scissor_channel_gap_mm"]), 12.0)

    subpieces_by_color = decompose_items_into_color_subpieces(cfg, silhouettes_meta)

    sheet_specs = [
        ("corte_rojo.svg", "vinyl_red_matte", "Rojo Mate — Cabecera, PH y Hormigón"),
        ("corte_blanco.svg", "vinyl_white_matte", "Blanco Mate — Cabecera, PZ, Metal, 5M y Calibres"),
        ("corte_amarillo_maiz.svg", "vinyl_maize_yellow_matte", "Amarillo Maíz Mate — Siluetas Iniciales, Plano, Torx y Madera"),
    ]

    sheets_info: dict[str, dict[str, Any]] = {}

    for filename, color_key, title in sheet_specs:
        subpieces = subpieces_by_color[color_key]
        raw_placements = _pack_guillotine_shelves(subpieces, safe_w, scissor_gap)
        svg_str, tight_w, tight_h, final_placements = _normalize_and_build_tight_sheet_svg(
            raw_placements
        )
        out_path = cricut_dir / filename
        out_path.write_text(svg_str, encoding="utf-8")

        sheets_info[filename] = {
            "filename": filename,
            "title": title,
            "color_key": color_key,
            "fill_hex": str(cfg["palette"][color_key]["hex"]),
            "width_mm": tight_w,
            "height_mm": tight_h,
            "roll_length_mm": roll_len,
            "spare_length_mm": round(max(0.0, roll_len - tight_h), 1),
            "path": out_path,
            "placements": [
                {
                    "sub_id": pl.sub_id,
                    "item_id": pl.item_id,
                    "filename": pl.filename,
                    "name": pl.name,
                    "badge_code": pl.badge_code,
                    "color_key": pl.color_key,
                    "fill_hex": pl.fill_hex,
                    "orig_w_mm": pl.orig_w_mm,
                    "orig_h_mm": pl.orig_h_mm,
                    "rotated_90": pl.rotated_90,
                    "x_mm": pl.x_mm,
                    "y_mm": pl.y_mm,
                    "placed_w_mm": pl.placed_w_mm,
                    "placed_h_mm": pl.placed_h_mm,
                    "paths": pl.paths,
                }
                for pl in final_placements
            ],
        }

    _write_readme_cricut(cfg, silhouettes_meta, sheets_info, cricut_dir / "README_CRICUT.md")

    return {
        "sheets": sheets_info,
        "scissor_gap_mm": scissor_gap,
        "safe_width_mm": safe_w,
    }


def _describe_item_colors(cfg: dict[str, Any], cricut_svg: str) -> str:
    root = ET.fromstring(cricut_svg)
    found: set[str] = set()
    for elem in root.iter(f"{{{SVG_NS}}}path"):
        ck, _ = snap_fill_to_vinyl_palette(elem.attrib.get("fill"), cfg)
        found.add(ck)
    labels = []
    short_names = {
        "vinyl_maize_yellow_matte": "Amarillo",
        "vinyl_white_matte": "Blanco",
        "vinyl_red_matte": "Rojo",
    }
    for ck in VINYL_COLOR_KEYS:
        if ck in found:
            labels.append(short_names[ck])
    return " + ".join(labels)


def _write_readme_cricut(
    cfg: dict[str, Any],
    silhouettes_meta: dict[str, dict[str, Any]],
    sheets_info: dict[str, dict[str, Any]],
    out_path: Path,
) -> None:
    """Write Spanish Cricut Design Space guide with exact 0.01 cm tight-bbox dimensions."""
    cricut = cfg["cricut"]
    n_items = len(cfg["vinyl_items"])
    included_items = [it for it in cfg["vinyl_items"] if it.get("include_in_cricut_sheet", True)]
    deferred_items = [it for it in cfg["vinyl_items"] if not it.get("include_in_cricut_sheet", True)]
    deferred_names = ", ".join(f"`{it['filename']}`" for it in deferred_items)

    lines = [
        "# Guía de Corte Tricolor en Cricut Maker 3 — «EL TALLER DE CARLOS»",
        "",
        "Todos los archivos SVG de esta carpeta están preparados a **escala real 1:1 en milímetros**, "
        "con **100% curvas vectoriales (`<path>`)**, fondo transparente, sin elementos `<text>` ni trazos `stroke` "
        "y sin marcos guía que la cuchilla pueda cortar por error.",
        "",
        "Las 3 hojas `corte_*.svg` están recortadas exactamente al **bounding box ajustado (*tight bbox*)** "
        "de sus trazos (`0,00 mm` sin márgenes fantasma), de modo que la medida que muestra la barra superior "
        "de **Cricut Design Space** coincide **al centímetro (`±0,01 cm`)** con las tablas inferiores.",
        "",
        f"> **Selección de corte inicial ({len(included_items)} de {n_items} piezas):** Las hojas `corte_rojo.svg`, "
        f"`corte_blanco.svg` y `corte_amarillo_maiz.svg` incluyen **únicamente las {len(included_items)} piezas "
        f"universales del pack inicial**. Las **{len(deferred_items)} piezas específicas** ({deferred_names}) "
        "se excluyen del corte inicial y quedan listas como archivos individuales 1:1 en esta misma carpeta para "
        "cortarlas cuando Carlos confirme qué modelos exactos tiene en su taller.",
        "",
        "## Pasos rápidos en Cricut Design Space",
        "",
        f"1. Pulsa **Subir → Subir imagen** y selecciona cada una de las 3 hojas de color (`corte_rojo.svg`, `corte_blanco.svg`, `corte_amarillo_maiz.svg`), o bien cualquier pieza individual (`01` a `{n_items:02d}`).",
        "2. Añádela al lienzo y **verifica en la barra superior de tamaño** que el ancho y el alto coinciden exactamente con la columna **Medida exacta en Cricut Design Space (cm)** (si Cricut reescalara al importar, introduce el ancho exacto con el candado de proporción cerrado).",
        "3. Con todo el diseño seleccionado, pulsa **Adjuntar (Attach)** para bloquear las posiciones relativas y los canales rectos de corte con tijera (`>= 12 mm`).",
        f"4. Pulsa **Hacerlo (Make It)** y elige **Sin tapete (Smart Materials)** → **Smart Vinyl – Permanente** (rollo `{cricut['roll_width_mm'] / 10:.0f} cm × {cricut['roll_length_mm'] / 1000:.2f} m`).",
        "5. Tras cortar y pelar (*weeding*), recorta cada sub-pieza por los canales rectos de tijera para guardarla en el `SOBRE VINILOS`.",
        "",
        "## 1. Hojas Tricolor de Corte Inicial (Smart Vinyl sin tapete)",
        "",
        "| Archivo | Color Smart Vinyl | Ancho × Alto exacto (mm) | Medida exacta en Cricut Design Space (cm) | Sub-piezas | Sobrante libre en rollo (152 cm) |",
        "| :--- | :--- | ---: | ---: | :---: | ---: |",
    ]

    for fname in ["corte_rojo.svg", "corte_blanco.svg", "corte_amarillo_maiz.svg"]:
        sh = sheets_info[fname]
        color_name = cfg["palette"][sh["color_key"]]["name"].split(" (")[0]
        w_mm = sh["width_mm"]
        h_mm = sh["height_mm"]
        spare_cm = sh["spare_length_mm"] / 10.0
        lines.append(
            f"| `{fname}` | {color_name} | `{w_mm:.2f} × {h_mm:.2f} mm` | "
            f"**`{w_mm / 10:.2f} × {h_mm / 10:.2f} cm`** | {len(sh['placements'])} | "
            f"`{spare_cm:.1f} cm` libres |"
        )

    lines.extend(
        [
            "",
            "### Detalle de sub-piezas por hoja de corte",
            "",
        ]
    )
    for fname in ["corte_rojo.svg", "corte_blanco.svg", "corte_amarillo_maiz.svg"]:
        sh = sheets_info[fname]
        sub_list = ", ".join(
            f"`{pl['badge_code']}` ({pl['name']})" for pl in sh["placements"]
        )
        lines.append(f"- **`{fname}` ({len(sh['placements'])}):** {sub_list}.")

    lines.extend(
        [
            "",
            f"## 2. Catálogo de las {n_items} Piezas Individuales (Escala 1:1)",
            "",
            "| Archivo | Pieza | Colores | Corte inicial | Lienzo SVG (mm) | Medida exacta en Cricut Design Space (cm) |",
            "| :--- | :--- | :--- | :---: | ---: | ---: |",
        ]
    )

    for item in cfg["vinyl_items"]:
        item_id = str(item["id"])
        meta = silhouettes_meta[item_id]
        w_mm = float(meta["width_mm"])
        h_mm = float(meta["height_mm"])
        bx0, by0, bx1, by1 = svg_tight_bbox(meta["cricut_svg"])
        tw_cm = (bx1 - bx0) / 10.0
        th_cm = (by1 - by0) / 10.0
        colors_desc = _describe_item_colors(cfg, meta["cricut_svg"])
        cut_flag = "Sí" if item.get("include_in_cricut_sheet", True) else "Bajo demanda"
        lines.append(
            f"| `{item['filename']}` | {item['name']} | {colors_desc} | {cut_flag} | "
            f"`{w_mm:.1f} × {h_mm:.1f} mm` | **`{tw_cm:.2f} × {th_cm:.2f} cm`** |"
        )

    lines.extend(
        [
            "",
            "---",
            "*Nota técnica: En los archivos individuales multicolor (`03`, `04`, `11`, `12`, `13`, `14`, `15`), "
            "los trazos están agrupados por color (`_yellow`, `_white`, `_red`) para que Cricut Design Space "
            "separe automáticamente cada color en su tapete/rollo correspondiente. Si en el futuro se corta "
            "`13_pistola_silicona.svg`, el rótulo rojo `SILICONA` se pega directamente sobre el cartucho amarillo.*",
            "",
        ]
    )

    out_path.write_text("\n".join(lines), encoding="utf-8")
