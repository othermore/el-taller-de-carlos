"""Main CLI build orchestrator for «EL TALLER DE CARLOS».

Usage:
    /opt/homebrew/bin/python3 src/build_all.py --phase 1
    /opt/homebrew/bin/python3 src/build_all.py --phase 2
    /opt/homebrew/bin/python3 src/build_all.py --phase 3
    /opt/homebrew/bin/python3 src/build_all.py --all
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

from layout_and_nesting import generate_cricut_nesting_sheets
from manual_builder import build_manual_pdf
from manual_diagrams import generate_all_manual_diagrams
from preview_generator import generate_all_previews
from svg_primitives import PROJECT_ROOT, load_config
from tool_silhouettes import generate_all_silhouettes
from web_planner_generator import generate_web_planner


def run_phase_1(config_path: Path | None = None) -> dict[str, dict[str, Any]]:
    """Execute Phase 1: parametric SVGs, Cricut nesting sheets, and 1:1 previews."""
    cfg = load_config(config_path)
    out_dir = PROJECT_ROOT / "output"
    editable_dir = out_dir / "svg_editable"
    cricut_dir = out_dir / "svg_cricut"
    preview_dir = out_dir / "preview"

    n_items = len(cfg["vinyl_items"])
    n_initial = sum(1 for it in cfg["vinyl_items"] if it.get("include_in_cricut_sheet", True))
    print(f"1/3 Generando las {n_items} piezas vectoriales (editable + curvas Cricut)...")
    silhouettes_meta = generate_all_silhouettes(cfg, editable_dir, cricut_dir)
    print(f"    -> {len(silhouettes_meta)} piezas exportadas en svg_editable/ y svg_cricut/")

    print(
        f"2/3 Generando hojas de corte inicial ({n_initial} piezas) Smart Vinyl Cricut Maker 3 + README_CRICUT.md..."
    )
    nesting_info = generate_cricut_nesting_sheets(cfg, silhouettes_meta, cricut_dir)
    for fname in ("corte_rojo.svg", "corte_blanco.svg", "corte_amarillo_maiz.svg"):
        sh = nesting_info["sheets"][fname]
        print(
            f"    -> {fname}: {sh['width_mm']:.2f} x {sh['height_mm']:.2f} mm "
            f"({len(sh['placements'])} sub-pieza/s, sobrante {sh['spare_length_mm'] / 10:.1f} cm)"
        )

    print("3/3 Generando vistas previas 1:1 (SVG + PNG) y panel HTML interactivo...")
    preview_paths = generate_all_previews(cfg, silhouettes_meta, nesting_info, preview_dir)
    print(f"    -> HTML interactivo: {preview_paths['html']}")
    print(f"    -> PNG plano general: {preview_paths['plano_png']}")
    print(f"    -> PNG catálogo {n_items} piezas: {preview_paths['catalogo_png']}")
    print(f"    -> PNG nesting Cricut: {preview_paths['nesting_png']}")
    print("Fase 1 completada.")
    return silhouettes_meta


def run_phase_2(
    config_path: Path | None = None,
    silhouettes_meta: dict[str, dict[str, Any]] | None = None,
) -> dict[str, dict[str, Any]]:
    """Execute Phase 2: technical PDF diagrams and LaTeX manual compilation."""
    cfg = load_config(config_path)
    manual_dir = PROJECT_ROOT / "manual"
    figures_dir = manual_dir / "figures"
    out_dir = PROJECT_ROOT / "output"
    preview_dir = out_dir / "preview"
    output_manual_dir = out_dir / "manual"

    if silhouettes_meta is None:
        silhouettes_meta = generate_all_silhouettes(
            cfg, out_dir / "svg_editable", out_dir / "svg_cricut"
        )

    print("1/2 Generando los 4 planos técnicos vectoriales (SVG -> PDF) en manual/figures/...")
    figs = generate_all_manual_diagrams(cfg, silhouettes_meta, figures_dir, preview_dir)
    for key, fpath in figs.items():
        print(f"    -> {key}: {fpath} ({fpath.stat().st_size / 1024:.1f} KB)")

    print("2/2 Generando los 3 PDFs LaTeX (Manual 7p, Vale 1p cartulina, Pegatinas Brother 2p) y PNGs...")
    result = build_manual_pdf(cfg, manual_dir, output_manual_dir)
    print(f"    -> Fuente LaTeX: {result['tex_path']}")
    print(
        f"    -> Manual Imprenta (7 págs): {result['pdf_path']} "
        f"({result['pdf_path'].stat().st_size / 1024:.1f} KB)"
    )
    print(
        f"    -> Vale Cartulina (1 pág):   {result['vale_pdf']} "
        f"({result['vale_pdf'].stat().st_size / 1024:.1f} KB)"
    )
    print(
        f"    -> Pegatinas Brother (2 págs): {result['brother_pdf']} "
        f"({result['brother_pdf'].stat().st_size / 1024:.1f} KB)"
    )
    print(
        f"    -> Páginas rasterizadas (180 DPI): {len(result['png_pages'])} manual + "
        f"{len(result['brother_pngs'])} Brother PNG en {output_manual_dir}"
    )
    print("Fase 2 completada.")
    return silhouettes_meta


def run_phase_3(
    config_path: Path | None = None,
    silhouettes_meta: dict[str, dict[str, Any]] | None = None,
) -> None:
    """Execute Phase 3: static 1:1 interactive web planner (`output/web/`)."""
    cfg = load_config(config_path)
    out_dir = PROJECT_ROOT / "output"
    web_dir = out_dir / "web"

    if silhouettes_meta is None:
        silhouettes_meta = generate_all_silhouettes(
            cfg, out_dir / "svg_editable", out_dir / "svg_cricut"
        )

    domain = cfg["project"].get("web_domain", "taller.kidux.org")
    print(f"1/1 Generando Planificador Web Interactivo 1:1 para {domain} en output/web/...")
    res = generate_web_planner(cfg, silhouettes_meta, web_dir)
    print(
        f"    -> Paquete estático: {res['index']} "
        f"({res['vinyl_count']} vinilos + {res['sublabel_count']} sub-etiquetas + {res['hardware_count']} tipos de soporte)"
    )
    print(f"    -> CNAME: {res['cname']} ({domain})")
    print(f"    -> Guía de despliegue: {res['readme']}")
    print("Fase 3 completada.")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Build deliverables for EL TALLER DE CARLOS from config.json."
    )
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--phase", type=int, choices=[1, 2, 3], help="Build phase 1, 2, or 3")
    group.add_argument("--all", action="store_true", help="Build all phases")
    parser.add_argument("--config", type=Path, default=None, help="Optional custom config.json path")
    args = parser.parse_args()

    silhouettes_meta: dict[str, dict[str, Any]] | None = None
    if args.all or args.phase == 1:
        silhouettes_meta = run_phase_1(args.config)
    if args.all or args.phase == 2:
        silhouettes_meta = run_phase_2(args.config, silhouettes_meta=silhouettes_meta)
    if args.all or args.phase == 3:
        run_phase_3(args.config, silhouettes_meta=silhouettes_meta)
    return 0


if __name__ == "__main__":
    sys.exit(main())
