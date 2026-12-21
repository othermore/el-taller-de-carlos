"""Parametric LaTeX (XeLaTeX) manual, standalone voucher, and Brother B&W sticker sheet builder.

Generates 3 production-ready PDFs dynamically from `config.json` into `output/manual/`:
1. `EL_TALLER_DE_CARLOS_Manual.pdf` (7 A4 pages — Print shop color 100g: Págs 1–7 Manual, without Vale annex).
2. `VALE_SILUETAS_CARLOS_A4.pdf` (1 A4 page — Separate print-shop heavy cardstock 200–250g).
3. `PEGATINAS_BOLSAS_A4_4x105x148_Brother.pdf` (1 A4 page — Home Brother MFC-L2710DW B&W
   monochrome laser on pre-cut 4x 105x148.5 mm adhesive sheets with >= 8 mm outer margin
   and >= 4.5 mm seam clearance).

Renders every page of the manual (`page_01.png`..`page_07.png`) and the Brother sticker
sheet (`pegatinas_brother_page_01.png`) at 180 DPI via `/opt/homebrew/bin/gs` for QA.
"""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any

XELATEX_BIN = "/opt/homebrew/bin/xelatex"
GS_BIN = "/opt/homebrew/bin/gs"


def _tex_escape(text: str) -> str:
    """Escape special LaTeX characters in dynamic strings from `config.json`."""
    replacements = [
        ("\\", r"\textbackslash{}"),
        ("&", r"\&"),
        ("%", r"\%"),
        ("$", r"\$"),
        ("#", r"\#"),
        ("_", r"\_"),
        ("{", r"\{"),
        ("}", r"\}"),
        ("~", r"\textasciitilde{}"),
        ("^", r"\textasciicircum{}"),
    ]
    out = str(text)
    for src, dst in replacements:
        out = out.replace(src, dst)
    out = out.replace("×", r"$\times$")
    out = out.replace("Ø", r"$\varnothing$")
    return out


def _es_num(val: float, decimals: int = 1) -> str:
    txt = f"{val:.{decimals}f}"
    if decimals > 0:
        txt = txt.rstrip("0").rstrip(".")
    return txt.replace(".", ",")


def _build_bags_table_rows(cfg: dict[str, Any]) -> str:
    rows: list[str] = []
    for bag in cfg["kit_bags"]:
        code = _tex_escape(bag["code"])
        title = _tex_escape(bag["title"])
        usage = _tex_escape(bag["usage_step"])
        is_d = bag["code"].strip().upper() == "BOLSA D"
        is_v = bag["code"].strip().upper() == "SOBRE VINILOS"
        if is_d:
            badge_bg = "RojoTaller"
            badge_fg = "white"
        elif is_v:
            badge_bg = "AmarilloMaiz"
            badge_fg = "GrisGu"
        else:
            badge_bg = "GrisGu"
            badge_fg = "white"

        items_tex = r" \textbullet{} ".join(_tex_escape(it) for it in bag["items"])
        if bag.get("warning"):
            items_tex += (
                r"\newline \textcolor{RojoTaller}{\textbf{\scriptsize AVISO: "
                + _tex_escape(bag["warning"])
                + r"}}"
            )
        rows.append(
            rf"\leavevmode\footnotesize\strut\CheckBoxCell & "
            rf"\leavevmode\tikz[baseline=(b.base)]\node[fill={badge_bg}, text={badge_fg}, inner xsep=3pt, inner ysep=1.7pt, minimum width=2.12cm, rounded corners=1.3pt, font=\dinfont\fontsize{{9.2}}{{10}}\selectfont] (b) {{\strut {code}}}; & "
            rf"\leavevmode{{\footnotesize\strut\textbf{{{title}}}: {items_tex}}} & "
            rf"\leavevmode{{\scriptsize\strut\color{{GrisMedio}}{usage}}} \\ \addlinespace[0.8pt]\midrule\addlinespace[1.3pt]"
        )
    if rows:
        rows[-1] = rows[-1].replace(
            r"\addlinespace[0.8pt]\midrule\addlinespace[1.3pt]",
            r"\addlinespace[0.8pt]\bottomrule",
        )
    return "\n".join(rows)


def _build_household_tools_grid(cfg: dict[str, Any]) -> str:
    tools = list(cfg["household_tools_needed"])
    half = (len(tools) + 1) // 2
    left_col = tools[:half]
    right_col = tools[half:]
    rows: list[str] = []
    for i in range(half):
        l_txt = rf"$\square$\hspace{{4pt}} {_tex_escape(left_col[i])}"
        r_txt = (
            rf"$\square$\hspace{{4pt}} {_tex_escape(right_col[i])}"
            if i < len(right_col)
            else ""
        )
        rows.append(rf"{l_txt} & {r_txt} \\")
    return "\n".join(rows)


def _common_manual_preamble(
    tot_w_cm: str, ph_cm: str, thick_mm: str
) -> str:
    return rf"""\documentclass[10pt,a4paper]{{article}}

\usepackage[a4paper, left=15mm, right=15mm, top=19mm, bottom=16mm, headheight=22pt, headsep=5mm, footskip=7mm]{{geometry}}
\usepackage{{fontspec}}
\usepackage[spanish, es-noshorthands]{{babel}}
\usepackage{{xcolor}}
\usepackage{{graphicx}}
\usepackage{{tikz}}
\usepackage{{tabularx}}
\usepackage{{booktabs}}
\usepackage{{enumitem}}
\usepackage{{amssymb}}
\usepackage{{fancyhdr}}
\usepackage{{array}}
\usepackage{{qrcode}}
\usepackage[most]{{tcolorbox}}

% --- Tipografías industriales del sistema (macOS verificado) ---
\setmainfont{{Helvetica Neue}}
\setsansfont{{Helvetica Neue}}
\newfontfamily\dinfont[
  Path=/System/Library/Fonts/Supplemental/,
  BoldFont=DIN Condensed Bold.ttf,
  Ligatures=TeX,
  LetterSpace=3.5
]{{DIN Condensed Bold.ttf}}

% --- Paleta Industrial Oficial ---
\definecolor{{GrisGu}}{{HTML}}{{2B2E31}}
\definecolor{{GrisOscuro}}{{HTML}}{{1F2225}}
\definecolor{{GrisMedio}}{{HTML}}{{525860}}
\definecolor{{GrisClaro}}{{HTML}}{{9CA3AF}}
\definecolor{{GrisFondo}}{{HTML}}{{F5F6F8}}
\definecolor{{GrisBorde}}{{HTML}}{{D1D5DB}}
\definecolor{{RojoTaller}}{{HTML}}{{D62828}}
\definecolor{{RojoFondo}}{{HTML}}{{FDF2F2}}
\definecolor{{AmarilloMaiz}}{{HTML}}{{F4B41A}}
\definecolor{{AmarilloFondo}}{{HTML}}{{FFFBEB}}
\definecolor{{AmarilloOscuro}}{{HTML}}{{92400E}}
\definecolor{{BlancoVinilo}}{{HTML}}{{F4F4F0}}
\definecolor{{VerdeOk}}{{HTML}}{{15803D}}

\setlength{{\parindent}}{{0pt}}
\setlength{{\parskip}}{{3.8pt}}
\renewcommand{{\arraystretch}}{{1.20}}
\setlist[itemize]{{leftmargin=14pt, itemsep=1.5pt, topsep=1.0pt, partopsep=0pt, parsep=0pt}}
\setlist[enumerate]{{leftmargin=15pt, itemsep=1.8pt, topsep=1.0pt, partopsep=0pt, parsep=0pt}}

% --- Encabezado y Pie Industrial ---
\pagestyle{{fancy}}
\fancyhf{{}}
\fancyhead[L]{{\dinfont\fontsize{{11}}{{12}}\selectfont\color{{RojoTaller}}EL TALLER DE \color{{GrisGu}}CARLOS}}
\fancyhead[R]{{\footnotesize\color{{GrisMedio}}MANUAL DE MONTAJE E INSTALACIÓN · SISTEMA MODULAR {tot_w_cm} $\times$ {ph_cm} CM}}
\renewcommand{{\headrulewidth}}{{0.8pt}}
\renewcommand{{\headrule}}{{\hbox to\headwidth{{\color{{AmarilloMaiz}}\leaders\hrule height \headrulewidth\hfill}}}}
\fancyfoot[L]{{\footnotesize\color{{GrisMedio}}Melamina Gris Gu ({thick_mm} mm) · Configuración modular libre}}
\fancyfoot[R]{{\dinfont\fontsize{{10.5}}{{11}}\selectfont\color{{GrisGu}}PÁGINA \thepage}}
\renewcommand{{\footrulewidth}}{{0.4pt}}
\renewcommand{{\footrule}}{{\hbox to\headwidth{{\color{{GrisBorde}}\leaders\hrule height \footrulewidth\hfill}}}}

% --- Comandos de Maquetación ---
\newcommand{{\CheckBoxCell}}{{\leavevmode\color{{GrisGu}}$\square$}}

\newcommand{{\SectionHeader}}[2]{{%
  \par\addvspace{{13pt}}%
  \noindent
  \begin{{tikzpicture}}[baseline=(current bounding box.south)]
    \fill[GrisGu] (0,0) rectangle (\textwidth, 0.90cm);
    \fill[AmarilloMaiz] (0,0) rectangle (0.20cm, 0.90cm);
    \fill[RojoTaller] (0.20cm, 0) rectangle (2.65cm, 0.90cm);
    \node[anchor=center, text=white] at (1.42cm, 0.45cm) {{\dinfont\fontsize{{13.5}}{{14}}\selectfont\textbf{{#1}}}};
    \node[anchor=west, text=BlancoVinilo] at (2.92cm, 0.45cm) {{\dinfont\fontsize{{15}}{{16}}\selectfont\textbf{{#2}}}};
  \end{{tikzpicture}}\par\nobreak\vspace{{1.0pt}}%
}}

\newcommand{{\SubHead}}[1]{{%
  \par\addvspace{{11.5pt}}%
  {{\setlength{{\parskip}}{{0pt}}%
   \noindent{{\dinfont\fontsize{{12.5}}{{13.5}}\selectfont\color{{GrisGu}}\textbf{{#1}}}}\par\nobreak\nointerlineskip\vspace{{2.2pt}}%
   \noindent{{\color{{AmarilloMaiz}}\rule{{2.4cm}}{{1.5pt}}\color{{GrisBorde}}\rule{{\dimexpr\textwidth-2.4cm}}{{0.5pt}}}}\par}}%
  \nobreak\vspace{{-1.4pt}}%
}}

% --- Cajas tcolorbox Oficiales ---
\newtcolorbox{{alertaRoja}}[1][]{{%
  enhanced,
  breakable=false,
  colback=RojoFondo,
  colframe=RojoTaller,
  boxrule=0.6pt,
  leftrule=4.2pt,
  arc=2.5pt,
  left=8pt, right=8pt, top=5.5pt, bottom=5.5pt,
  before skip=5pt, after skip=5pt,
  title={{\dinfont\fontsize{{12}}{{13}}\selectfont\color{{white}}\textbf{{#1}}}},
  colbacktitle=RojoTaller,
  attach boxed title to top left={{xshift=0mm, yshift=-0.5mm}},
  boxed title style={{arc=1.5pt, top=2.5pt, bottom=2.5pt, left=7pt, right=7pt, boxrule=0pt}}
}}

\newtcolorbox{{trucoTaller}}[1][]{{%
  enhanced,
  breakable=false,
  colback=AmarilloFondo,
  colframe=AmarilloMaiz,
  boxrule=0.6pt,
  leftrule=4.2pt,
  arc=2.5pt,
  left=8pt, right=8pt, top=5.5pt, bottom=5.5pt,
  before skip=5pt, after skip=5pt,
  title={{\dinfont\fontsize{{11.5}}{{12.5}}\selectfont\color{{GrisGu}}\textbf{{#1}}}},
  colbacktitle=AmarilloMaiz,
  attach boxed title to top left={{xshift=0mm, yshift=-0.5mm}},
  boxed title style={{arc=1.5pt, top=2.5pt, bottom=2.5pt, left=7pt, right=7pt, boxrule=0pt}}
}}
"""


def _build_vale_page_body(web_domain: str, web_url: str, banner_title: str) -> str:
    """Build the A4 voucher page body shared between Manual Page 8 and standalone Vale PDF."""
    return rf"""\thispagestyle{{empty}}
\vspace*{{-7mm}}
\noindent
\begin{{tikzpicture}}
  \fill[GrisGu] (0,0) rectangle (\textwidth, 1.05cm);
  \fill[RojoTaller] (0,0) rectangle (\textwidth, 0.12cm);
  \node[anchor=west, text=BlancoVinilo] at (0.35cm, 0.66cm) {{\dinfont\fontsize{{14}}{{15}}\selectfont {banner_title}}};
  \node[anchor=west, text=GrisClaro] at (0.35cm, 0.28cm) {{\scriptsize Recortar por la línea discontinua exterior y entregar junto al sobre de vinilos (recomendado en cartulina 200--250 g).}};
\end{{tikzpicture}}

\vspace{{10mm}}
\begin{{center}}
\begin{{tikzpicture}}
  % Línea exterior de corte con tijera
  \draw[dashed, line width=1.0pt, color=GrisMedio] (0,0) rectangle (17.2cm, 21.8cm);
  \node[fill=white, inner sep=3pt, font=\footnotesize\color{{GrisMedio}}] at (2.4cm, 21.8cm) {{$\blacktriangleright$ RECORTAR POR LA LÍNEA DISCONTINUA}};
  \node[fill=white, inner sep=3pt, font=\footnotesize\color{{GrisMedio}}] at (14.8cm, 0.0cm) {{$\blacktriangleright$ RECORTAR}};

  % Placa industrial principal Gris Gu
  \fill[GrisGu] (0.35cm, 0.35cm) rectangle (16.85cm, 21.45cm);
  \draw[AmarilloMaiz, line width=2.2pt] (0.62cm, 0.62cm) rectangle (16.58cm, 21.18cm);
  \draw[white, opacity=0.22, line width=0.6pt] (0.82cm, 0.82cm) rectangle (16.38cm, 20.98cm);

  % 4 remaches metálicos de esquina
  \foreach \rx/\ry in {{1.15/20.65, 16.05/20.65, 1.15/1.15, 16.05/1.15}} {{
    \fill[GrisClaro] (\rx, \ry) circle (0.19cm);
    \draw[GrisOscuro, line width=0.8pt] (\rx, \ry) circle (0.19cm);
    \draw[GrisOscuro, line width=0.6pt] (\rx-0.11, \ry-0.11) -- (\rx+0.11, \ry+0.11);
  }}

  % Sello superior rojo
  \fill[RojoTaller] (2.2cm, 19.35cm) rectangle (15.0cm, 20.30cm);
  \node[text=white] at (8.6cm, 19.82cm) {{\dinfont\fontsize{{15}}{{16}}\selectfont\textbf{{VALE OFICIAL · AMPLIACIÓN «EL TALLER DE CARLOS»}}}};

  % Titular protagonista
  \node[text=AmarilloMaiz, align=center] at (8.6cm, 17.55cm) {{\dinfont\fontsize{{40}}{{42}}\selectfont\textbf{{VALE POR SILUETAS}}}};
  \node[text=BlancoVinilo, align=center] at (8.6cm, 15.95cm) {{\dinfont\fontsize{{40}}{{42}}\selectfont\textbf{{DE VINILO A MEDIDA}}}};

  % Subtítulo en pastilla
  \fill[GrisOscuro] (2.4cm, 14.35cm) rectangle (14.8cm, 15.10cm);
  \draw[AmarilloMaiz, line width=0.9pt] (2.4cm, 14.35cm) rectangle (14.8cm, 15.10cm);
  \node[text=AmarilloMaiz] at (8.6cm, 14.72cm) {{\dinfont\fontsize{{12.5}}{{13}}\selectfont EDICIÓN ILIMITADA AMIGO INVISIBLE · ESCALA REAL 1:1}};

  % Texto cercano de bienvenida
  \node[anchor=north, text=BlancoVinilo, align=center] at (8.6cm, 13.88cm) {{%
    \begin{{minipage}}{{13.9cm}}
      \centering\normalsize
      Este vale sirve para \textbf{{\color{{AmarilloMaiz}}encargar las siluetas de tus propias herramientas}}, indicando el \textbf{{tipo de herramienta y su tamaño exacto}} para diseñarlas y cortarlas a escala 1:1.\\[3.5pt]
      {{\small\color{{GrisClaro}}\textit{{Ejemplos: cúters, pistola de silicona, sierra de arco, llaves Allen, sargentos, nivel o cualquier otra herramienta de tu taller.}}}}\\[3.5pt]
      Canjéalo las veces que quieras y recibirás cada vinilo permanente mate listo para pegar sobre tu melamina Gris Gu.
    \end{{minipage}}
  }};

  % 3 Tarjetas de pasos (1, 2, 3) equilibradas con pie técnico
  \foreach \num/\xcard/\titulo/\desc/\foot in {{
    1/1.25/COLOCA Y MIDE/{{Pon tu herramienta plana sobre una mesa o folio junto a un flexómetro o regla.}}/{{Referencia real 1:1}},
    2/6.25/TIPO Y MEDIDAS/{{Haz una foto cenital e indica el tipo de herramienta y su largo $\times$ ancho exactos en cm.}}/{{Tipo + tamaño exacto}},
    3/11.25/ENVÍA Y PEGA/{{Mándamela por WhatsApp (o con tu enlace web) y te entrego el vinilo cortado a 1:1.}}/{{Gratis e ilimitado}}
  }} {{
    \fill[white] (\xcard cm, 5.75cm) rectangle (\xcard cm + 4.70cm, 10.65cm);
    \fill[AmarilloMaiz] (\xcard cm, 9.72cm) rectangle (\xcard cm + 4.70cm, 10.65cm);
    \fill[GrisGu] (\xcard cm + 0.18cm, 9.88cm) rectangle (\xcard cm + 0.88cm, 10.48cm);
    \node[text=AmarilloMaiz] at (\xcard cm + 0.53cm, 10.18cm) {{\dinfont\fontsize{{15}}{{16}}\selectfont \num}};
    \node[anchor=west, text=GrisGu] at (\xcard cm + 1.05cm, 10.18cm) {{\dinfont\fontsize{{13.5}}{{14}}\selectfont \titulo}};
    \node[anchor=north, text=GrisGu, align=center] at (\xcard cm + 2.35cm, 9.20cm) {{%
      \begin{{minipage}}{{4.1cm}}
        \centering\small\sffamily \desc
      \end{{minipage}}
    }};
    \draw[AmarilloMaiz, line width=1.2pt] (\xcard cm + 0.65cm, 6.52cm) -- (\xcard cm + 4.05cm, 6.52cm);
    \node[text=GrisMedio] at (\xcard cm + 2.35cm, 6.12cm) {{\dinfont\fontsize{{10}}{{11}}\selectfont \foot}};
  }}

  % Nota inferior con QR compacto + taller.kidux.org
  \fill[GrisOscuro] (1.25cm, 2.75cm) rectangle (15.95cm, 5.20cm);
  \draw[RojoTaller, line width=1.0pt] (1.25cm, 2.75cm) rectangle (15.95cm, 5.20cm);
  \node[anchor=west, text=BlancoVinilo, align=left] at (1.55cm, 3.98cm) {{%
    \begin{{minipage}}{{11.4cm}}
      \small
      \textbf{{\color{{AmarilloMaiz}}PLANIFICADOR WEB 1:1 — {web_domain}}}\\[3pt]
      Todas las siluetas nuevas que diseñemos para ti aparecerán automáticamente en \textbf{{\color{{AmarilloMaiz}}{web_domain}}} para que las muevas, rotes y pruebes en tu panel antes de pegarlas. También puedes enviarme el enlace de tu diseño por WhatsApp.\\[2.5pt]
      {{\footnotesize\color{{GrisClaro}}\textbf{{Colores:}} Amarillo Maíz Mate (siluetas) · Blanco Mate (calibres) · Rojo Mate (acentos).}}
    \end{{minipage}}
  }};
  \fill[white] (13.45cm, 2.95cm) rectangle (15.72cm, 5.02cm);
  \node[anchor=center] at (14.585cm, 4.14cm) {{\qrcode[height=15mm]{{{web_url}}}}};
  \node[anchor=center, text=GrisGu] at (14.585cm, 3.16cm) {{\dinfont\fontsize{{8.2}}{{8.5}}\selectfont {web_domain}}};

  % Banda inferior de firma y validez
  \draw[GrisClaro, opacity=0.45, line width=0.6pt] (1.25cm, 2.25cm) -- (15.95cm, 2.25cm);
  \node[anchor=west, text=BlancoVinilo] at (1.35cm, 1.55cm) {{\dinfont\fontsize{{12}}{{13}}\selectfont TITULAR: \color{{AmarilloMaiz}}CARLOS}};
  \node[anchor=center, text=BlancoVinilo] at (8.6cm, 1.55cm) {{\dinfont\fontsize{{12}}{{13}}\selectfont WEB: \color{{AmarilloMaiz}}{web_domain}}};
  \node[anchor=east, text=BlancoVinilo] at (15.85cm, 1.55cm) {{\dinfont\fontsize{{12}}{{13}}\selectfont CADUCIDAD: \color{{RojoTaller}}NUNCA}};
\end{{tikzpicture}}
\end{{center}}"""


def build_latex_source(cfg: dict[str, Any]) -> str:
    """Generate the clean 7-page A4 print-shop manual dynamically from `config.json`."""
    panels = cfg["panels"]
    wh = panels["wall_holes"]
    acc = cfg["parameterized_accessories"]
    moko = acc["moko_magnetic_box"]
    yeabett = acc["yeabett_drill_holder"]
    parfco = acc["parfco_screwdriver_holder"]
    magbar = acc["magnetic_bar_30cm"]
    zalati = acc["zalati_neodymium_magnets"]

    pw_cm = _es_num(float(panels["width_mm"]) / 10.0, 1)
    ph_cm = _es_num(float(panels["height_mm"]) / 10.0, 0)
    tot_w_cm = _es_num(float(panels["total_width_mm"]) / 10.0, 1)
    thick_mm = _es_num(float(panels["thickness_mm"]), 0)
    gap_mm = _es_num(float(panels["gap_between_panels_mm"]), 0)
    inset_cm = _es_num(float(wh["inset_x_mm"]) / 10.0, 1)
    inset_mm = _es_num(float(wh["inset_x_mm"]), 0)
    drill_d = _es_num(float(wh["panel_drill_diameter_mm"]), 0)
    wall_d = _es_num(float(wh["wall_plug_diameter_mm"]), 0)
    wall_l = _es_num(float(wh["wall_plug_length_mm"]), 0)
    spacer_mm = _es_num(float(wh["back_spacer_thickness_mm"]), 0)

    yw_cm = _es_num(float(yeabett["width_mm"]) / 10.0, 0)
    yh_cm = _es_num(float(yeabett["height_mm"]) / 10.0, 1)
    yd_cm = _es_num(float(yeabett["depth_mm"]) / 10.0, 0)
    y_margin = _es_num(float(yeabett["side_margin_mm"]), 1)
    y_outer_min_cm = _es_num(float(yeabett.get("outer_holes_spacing_min_mm", 350.0)) / 10.0, 0)
    y_outer_max_cm = _es_num(float(yeabett.get("outer_holes_spacing_max_mm", 360.0)) / 10.0, 0)
    y_outer_range = f"{y_outer_min_cm}--{y_outer_max_cm} cm"
    y_top_mm = _es_num(float(yeabett["top_clearance_mm"]), 0)

    moko_w_cm = _es_num(float(moko["width_mm"]) / 10.0, 1)
    moko_h_cm = _es_num(float(moko["height_mm"]) / 10.0, 1)
    moko_w_mm = _es_num(float(moko["width_mm"]), 0)
    moko_h_mm = _es_num(float(moko["height_mm"]), 0)
    moko_top_mm = _es_num(float(moko["topper_protrusion_above_mm"]), 0)
    moko_up_cm = _es_num(float(moko.get("upper_backplate_height_mm", 45.0)) / 10.0, 1)
    moko_fr_cm = _es_num(float(moko.get("front_pocket_height_mm", 75.0)) / 10.0, 1)

    parfco_w_cm = _es_num(float(parfco["width_mm"]) / 10.0, 0)
    parfco_holes = int(parfco["holes_count"])
    magbar_w_cm = _es_num(float(magbar["width_mm"]) / 10.0, 0)
    magbar_h_cm = _es_num(float(magbar["height_mm"]) / 10.0, 1)
    magbar_act_cm = _es_num(float(magbar.get("active_magnetic_width_mm", 245.0)) / 10.0, 1)
    magbar_ear_cm = _es_num(float(magbar.get("dead_end_ear_mm", 32.5)) / 10.0, 2)
    magbar_cnt = int(magbar["count"])
    magbar_kg = _es_num(float(magbar["capacity_kg"]), 0)
    zalati_cnt = int(zalati["count"])

    bags_rows = _build_bags_table_rows(cfg)
    tools_rows = _build_household_tools_grid(cfg)

    included_cnt = sum(
        1 for it in cfg["vinyl_items"] if it.get("include_in_cricut_sheet", True)
    )
    web_domain = _tex_escape(str(cfg["project"].get("web_domain", "taller.kidux.org")))
    web_url = str(cfg["project"].get("web_url", f"https://{web_domain}"))
    version_str = _tex_escape(str(cfg["project"].get("version", "1.3.0")))

    preamble = _common_manual_preamble(tot_w_cm, ph_cm, thick_mm)

    tex = rf"""% ==============================================================================
% EL TALLER DE CARLOS — Manual de Montaje e Instalación (7 Páginas A4 · Imprenta)
% Generado paramétricamente desde config.json por src/manual_builder.py
% ==============================================================================
{preamble}
\begin{{document}}

% ==============================================================================
% PÁGINA 1 — PORTADA INDUSTRIAL DE REGALO
% ==============================================================================
\thispagestyle{{empty}}
\vspace*{{-9mm}}
\noindent
\begin{{tikzpicture}}
  \fill[GrisGu] (0,0) rectangle (\textwidth, 9.3cm);
  \fill[AmarilloMaiz] (0, 9.04cm) rectangle (\textwidth, 9.3cm);
  \fill[RojoTaller] (0, 9.04cm) rectangle (4.2cm, 9.3cm);
  \foreach \x in {{1.2, 2.4, ..., 17.0}} {{
    \draw[white, opacity=0.04, line width=0.4pt] (\x, 0.2) -- (\x, 8.95);
  }}
  \foreach \y in {{1.2, 2.4, ..., 8.4}} {{
    \draw[white, opacity=0.04, line width=0.4pt] (0.2, \y) -- (17.8, \y);
  }}
  \node[anchor=west, fill=GrisOscuro, draw=AmarilloMaiz, line width=0.8pt, inner xsep=8pt, inner ysep=3.5pt]
    at (0.85cm, 8.15cm) {{\dinfont\fontsize{{10}}{{10.5}}\selectfont\color{{AmarilloMaiz}}MODULAR WORKSHOP SYSTEM · ESCALA 1:1 · {tot_w_cm} $\times$ {ph_cm} CM}};
  \node[anchor=east, text=GrisClaro]
    at (\textwidth-0.85cm, 8.15cm) {{\dinfont\fontsize{{10}}{{10.5}}\selectfont EDICIÓN REGALO · AMIGO INVISIBLE}};

  \node[anchor=west, text=RojoTaller] at (0.85cm, 6.45cm) {{\dinfont\fontsize{{32}}{{34}}\selectfont EL TALLER DE}};
  \node[anchor=west, text=BlancoVinilo] at (0.80cm, 4.15cm) {{\dinfont\fontsize{{72}}{{72}}\selectfont CARLOS}};

  \fill[GrisOscuro] (12.60cm, 3.65cm) rectangle (13.68cm, 6.25cm);
  \fill[GrisOscuro] (13.84cm, 3.65cm) rectangle (14.92cm, 6.25cm);
  \fill[GrisOscuro] (15.08cm, 3.65cm) rectangle (16.16cm, 6.25cm);
  \fill[GrisOscuro] (16.32cm, 3.65cm) rectangle (17.40cm, 6.25cm);
  \draw[AmarilloMaiz, opacity=0.75, line width=0.7pt] (12.60cm, 3.65cm) rectangle (13.68cm, 6.25cm);
  \draw[AmarilloMaiz, opacity=0.75, line width=0.7pt] (13.84cm, 3.65cm) rectangle (14.92cm, 6.25cm);
  \draw[AmarilloMaiz, opacity=0.75, line width=0.7pt] (15.08cm, 3.65cm) rectangle (16.16cm, 6.25cm);
  \draw[AmarilloMaiz, opacity=0.75, line width=0.7pt] (16.32cm, 3.65cm) rectangle (17.40cm, 6.25cm);
  \fill[RojoTaller] (13.98cm, 5.98cm) rectangle (14.78cm, 6.10cm);
  \fill[BlancoVinilo] (13.98cm, 5.72cm) rectangle (14.78cm, 5.92cm);
  \fill[AmarilloMaiz] (12.76cm, 4.95cm) rectangle (13.10cm, 6.08cm);
  \fill[AmarilloMaiz] (13.20cm, 5.15cm) rectangle (13.54cm, 6.08cm);
  \fill[AmarilloMaiz] (15.22cm, 4.55cm) rectangle (16.02cm, 5.20cm);
  \node[anchor=north, text=GrisClaro] at (15.00cm, 3.55cm) {{\dinfont\fontsize{{8.5}}{{9}}\selectfont 4 PANELES · {tot_w_cm} $\times$ {ph_cm} CM}};

  \fill[RojoTaller] (0.85cm, 2.55cm) rectangle (3.85cm, 2.71cm);
  \fill[BlancoVinilo] (4.00cm, 2.55cm) rectangle (7.00cm, 2.71cm);
  \fill[AmarilloMaiz] (7.15cm, 2.55cm) rectangle (\textwidth-0.85cm, 2.71cm);

  \node[anchor=west, text=BlancoVinilo] at (0.85cm, 1.65cm) {{\dinfont\fontsize{{21}}{{22}}\selectfont MANUAL DE MONTAJE E INSTALACIÓN}};
  \node[anchor=west, text=GrisClaro] at (0.85cm, 0.85cm) {{\sffamily\small Panel Organizador Modular de 4 Tableros en Melamina Gris Gu + Soportes de Acero + Vinilo Tricolor}};
\end{{tikzpicture}}

\vspace{{3.5mm}}

{{\setlength{{\parskip}}{{0pt}}%
\noindent
\begin{{tabularx}}{{\textwidth}}{{@{{}}X@{{\hspace{{2.5mm}}}}X@{{\hspace{{2.5mm}}}}X@{{\hspace{{2.5mm}}}}X@{{}}}}
  \begin{{tcolorbox}}[colback=GrisFondo, colframe=GrisGu, boxrule=0.6pt, toprule=2.5pt, arc=2pt, left=5.5pt, right=5.5pt, top=5pt, bottom=5pt, height=2.25cm]
    {{\dinfont\fontsize{{9}}{{9.5}}\selectfont\color{{GrisMedio}}ESTRUCTURA}}\\[2pt]
    {{\dinfont\fontsize{{15.5}}{{16.5}}\selectfont\color{{GrisGu}}4 TABLEROS}}\\[2pt]
    {{\scriptsize {pw_cm} $\times$ {ph_cm} $\times$ 1,6 cm\\Melamina Gris Gu mate}}
  \end{{tcolorbox}} &
  \begin{{tcolorbox}}[colback=GrisFondo, colframe=AmarilloMaiz, boxrule=0.6pt, toprule=2.5pt, arc=2pt, left=5.5pt, right=5.5pt, top=5pt, bottom=5pt, height=2.25cm]
    {{\dinfont\fontsize{{9}}{{9.5}}\selectfont\color{{GrisMedio}}SUPERFICIE TOTAL}}\\[2pt]
    {{\dinfont\fontsize{{15.5}}{{16.5}}\selectfont\color{{GrisGu}}{tot_w_cm} $\times$ {ph_cm} CM}}\\[2pt]
    {{\scriptsize 3 juntas exactas de {gap_mm} mm\\Separación pared {spacer_mm} mm}}
  \end{{tcolorbox}} &
  \begin{{tcolorbox}}[colback=GrisFondo, colframe=RojoTaller, boxrule=0.6pt, toprule=2.5pt, arc=2pt, left=5.5pt, right=5.5pt, top=5pt, bottom=5pt, height=2.25cm]
    {{\dinfont\fontsize{{9}}{{9.5}}\selectfont\color{{GrisMedio}}DISTRIBUCIÓN}}\\[2pt]
    {{\dinfont\fontsize{{15.5}}{{16.5}}\selectfont\color{{GrisGu}}MODULAR}}\\[2pt]
    {{\scriptsize Tableros sin perforar\\Soportes a tu medida}}
  \end{{tcolorbox}} &
  \begin{{tcolorbox}}[colback=GrisFondo, colframe=GrisGu, boxrule=0.6pt, toprule=2.5pt, arc=2pt, left=5.5pt, right=5.5pt, top=5pt, bottom=5pt, height=2.25cm]
    {{\dinfont\fontsize{{9}}{{9.5}}\selectfont\color{{GrisMedio}}ACABADO GRÁFICO}}\\[2pt]
    {{\dinfont\fontsize{{15.5}}{{16.5}}\selectfont\color{{GrisGu}}TRICOLOR + VALE}}\\[2pt]
    {{\scriptsize Pack inicial + Tarjetón Vale\\para siluetas a medida 1:1}}
  \end{{tcolorbox}}
\end{{tabularx}}}}

\vspace{{2mm}}

\begin{{trucoTaller}}[¡BIENVENIDO A TU NUEVO TALLER, CARLOS!]
  {{\small Este panel organizador modular está pensado para estrenar tu garaje como se merece: con todas tus herramientas siempre a la vista y ordenadas al milímetro.
  \textbf{{Los vinilos sobre la caja MoKo ya vienen colocados}}; los 4 paneles llegan limpios y sin perforar, el rótulo «EL TALLER DE CARLOS» y las siluetas van en el \textbf{{SOBRE VINILOS}} (con un trozo grande de Transfer Tape), y la tornillería está clasificada en bolsitas (\textbf{{Bolsas A a F}}). Antes de taladrar, puedes probar tu propia distribución a escala 1:1 desde el móvil o PC en \textbf{{\color{{RojoTaller}}{web_domain}}}, y junto al sobre tienes tu tarjetón \textbf{{«Vale por siluetas a medida»}} para encargar tus herramientas indicando su tipo y tamaño exactos.}}
\end{{trucoTaller}}

\SubHead{{GUÍA RÁPIDA DE CONTENIDO}}
\noindent{{\setlength{{\parskip}}{{0pt}}\renewcommand{{\arraystretch}}{{1.28}}\small
\begin{{tabularx}}{{\textwidth}}{{@{{}} >{{\leavevmode\dinfont\fontsize{{10.5}}{{12}}\selectfont\color{{RojoTaller}}}}p{{1.55cm}} >{{\leavevmode\bfseries\color{{GrisGu}}}}p{{4.95cm}} >{{\leavevmode\raggedright\arraybackslash}}X @{{}}}}
  \strut PÁG. 2 & \strut Inventario y Herramientas & \strut Checklist de Bolsas A--F, Sobre Vinilos (+ Transfer Tape) y herramientas de casa. \\
  \strut PÁG. 3 & \strut Plano General 1:1 & \strut Vista completa del sistema ({tot_w_cm} $\times$ {ph_cm} cm) y QR a {web_domain}. \\
  \strut PÁG. 4 & \strut Paso 1 · Taladrado & \strut Diseño en {web_domain}, 16 esquinas ({inset_cm} cm), rejilla ({y_outer_range}) y corte limpio. \\
  \strut PÁG. 5 & \strut Paso 2 · Soportes en Mesa & \strut Rejilla, barras {magbar_w_cm} cm (imán {magbar_act_cm} cm), PARFCO (espesor {thick_mm} mm) y caja MoKo. \\
  \strut PÁG. 6 & \strut Paso 3 · Colgado en Pared & \strut Tacos Fischer {wall_d}$\times${wall_l}, tuercas espaciadoras ({spacer_mm} mm) y juntas de {gap_mm} mm. \\
  \strut PÁG. 7 & \strut Paso 4 · Vinilos y Trucos & \strut Aplicación con Transfer Tape, ganchos, imanes de neodimio y trucos de colgado. \\
\end{{tabularx}}}}

\vfill
\noindent
\begin{{tikzpicture}}
  \fill[GrisFondo] (0,0) rectangle (\textwidth, 0.80cm);
  \fill[GrisGu] (0,0) rectangle (0.18cm, 0.80cm);
  \node[anchor=west, text=GrisMedio] at (0.45cm, 0.40cm) {{\footnotesize\textbf{{Tiempo estimado de montaje:}} 90--120 min (recomendado entre 2 personas para colgar en pared).}};
  \node[anchor=east, text=GrisGu] at (\textwidth-0.35cm, 0.40cm) {{\dinfont\fontsize{{10}}{{11}}\selectfont {web_domain} · ESCALA 1:1}};
\end{{tikzpicture}}

% ==============================================================================
% PÁGINA 2 — INVENTARIO DEL KIT (BOLSAS A-F) + HERRAMIENTAS DE CASA
% ==============================================================================
\newpage
\SectionHeader{{SECCIÓN 1}}{{QUÉ INCLUYE TU KIT (CHECKLIST POR BOLSITAS)}}

{{\small Antes de empezar, comprueba que tienes todos los componentes sobre la mesa. Toda la tornillería se ha clasificado por fases para que nunca mezcles tornillos largos con la melamina de \textbf{{{thick_mm} mm}}.}}

\SubHead{{A) TABLEROS Y SOPORTES PRINCIPALES}}
\noindent{{\setlength{{\parskip}}{{0pt}}\renewcommand{{\arraystretch}}{{1.12}}\footnotesize
\begin{{tabularx}}{{\textwidth}}{{@{{}} >{{\leavevmode\raggedright\arraybackslash}}X @{{\hspace{{4mm}}}} >{{\leavevmode\raggedright\arraybackslash}}X @{{}}}}
  $\square$\hspace{{4pt}}\textbf{{4 Tableros Melamina Gris Gu}} ({pw_cm} $\times$ {ph_cm} $\times$ 1,6 cm; limpios y sin perforar) &
  $\square$\hspace{{4pt}}\textbf{{1 Rejilla 4 Taladros Yeabett}} (acero negro {yw_cm} $\times$ {yh_cm} cm, fondo {yd_cm} cm) \\
  $\square$\hspace{{4pt}}\textbf{{{magbar_cnt} Barras Magnéticas {magbar_w_cm} $\times$ {magbar_h_cm} cm}} (imán útil {magbar_act_cm} cm, {magbar_kg} kg/barra) &
  $\square$\hspace{{4pt}}\textbf{{1 Portadestornilladores PARFCO}} (acero negro {parfco_w_cm} cm, {parfco_holes} orificios) \\
  $\square$\hspace{{4pt}}\textbf{{1 Caja Organizadora MoKo}} ({moko_w_cm} $\times$ {moko_h_cm} cm; vinilos frontales instalados) &
  $\square$\hspace{{4pt}}\textbf{{1 Juego 4 Espátulas Plásticas}} (8 a 15 $\times$ 18 cm; aplicar vinilos y colgar) \\
  \multicolumn{{2}}{{@{{}}l@{{}}}}{{$\square$\hspace{{4pt}}\textbf{{1 Sobre Vinilos Tricolor + Transfer Tape}} (rótulo, siluetas, muestra MoKo y lámina grande nueva) + \textbf{{Tarjetón Vale}}}} \\
\end{{tabularx}}}}

\SubHead{{B) TORNILLERÍA Y ACCESORIOS CLASIFICADOS POR BOLSAS}}
\noindent{{\setlength{{\parskip}}{{0pt}}\renewcommand{{\arraystretch}}{{1.01}}\setlength{{\tabcolsep}}{{4pt}}
\begin{{tabularx}}{{\textwidth}}{{@{{}} c c >{{\leavevmode\raggedright\arraybackslash}}X >{{\leavevmode\raggedright\arraybackslash}}p{{2.60cm}} @{{}}}}
  \toprule
  \footnotesize\textbf{{OK}} & \footnotesize\textbf{{BOLSA}} & \footnotesize\textbf{{CONTENIDO DETALLADO}} & \footnotesize\textbf{{CUÁNDO SE USA}} \\
  \midrule\addlinespace[1.3pt]
  {bags_rows}
\end{{tabularx}}}}

\SectionHeader{{SECCIÓN 2}}{{HERRAMIENTAS QUE NECESITARÁS DE CASA}}

{{\small Prepara estas herramientas domésticas antes de iniciar el Paso 1 para trabajar de corrido y conseguir un acabado limpio:}}

\vspace{{0.5mm}}
\noindent
\begin{{tcolorbox}}[colback=GrisFondo, colframe=GrisBorde, boxrule=0.6pt, arc=2.5pt, left=7pt, right=7pt, top=3.5pt, bottom=3.5pt]
  {{\setlength{{\parskip}}{{0pt}}\renewcommand{{\arraystretch}}{{1.10}}\footnotesize
  \begin{{tabularx}}{{\textwidth}}{{@{{}} >{{\leavevmode\raggedright\arraybackslash}}X @{{\hspace{{4mm}}}} >{{\leavevmode\raggedright\arraybackslash}}X @{{}}}}
    {tools_rows}
  \end{{tabularx}}}}
\end{{tcolorbox}}

% ==============================================================================
% PÁGINA 3 — PLANO GENERAL 1:1 (EJEMPLO ORIENTATIVO + QR)
% ==============================================================================
\newpage
\SectionHeader{{SECCIÓN 3}}{{PLANO GENERAL A ESCALA ({tot_w_cm} $\times$ {ph_cm} CM)}}

A continuación se muestra un alzado completo a escala de los 4 paneles montados con sus juntas de \textbf{{{gap_mm} mm}} y todos los accesorios y siluetas colocados como referencia visual:

\vspace{{2mm}}
\noindent
\begin{{tcolorbox}}[colback=white, colframe=GrisBorde, boxrule=0.8pt, arc=2pt, left=3pt, right=3pt, top=3pt, bottom=3pt]
  \centering
  \includegraphics[width=\textwidth]{{../manual/figures/fig_01_plano_general.pdf}}
\end{{tcolorbox}}

\vspace{{1.5mm}}
\begin{{trucoTaller}}[IMPORTANTE: EJEMPLO ORIENTATIVO · PRUEBA TU PROPIO DISEÑO EN {web_domain}]
  {{\setlength{{\parskip}}{{0pt}}%
  \noindent
  \begin{{tabularx}}{{\linewidth}}{{@{{}} X @{{\hspace{{4mm}}}} c @{{}}}}
    \parbox[c]{{\linewidth}}{{%
      {{\small \textbf{{Los 4 tableros llegan completamente limpios y sin perforar}} (el rótulo \textbf{{«EL TALLER DE CARLOS»}} y todas las siluetas van en el sobre para que los coloques donde prefieras).
      Tienes libertad total para distribuir la rejilla de taladros, las {magbar_cnt} barras magnéticas, el portadestornilladores, la caja MoKo y tus vinilos donde más cómodo te resulte.\\[3pt]
      \textbf{{\color{{RojoTaller}}Configurador Web 1:1:}} Escanea el QR o entra en \textbf{{\color{{GrisGu}}{web_domain}}} desde el móvil o PC para \textbf{{arrastrar, rotar (0°--360°)}} soportes y siluetas, añadir tus propias herramientas y descargar tus cotas exactas antes de taladrar.}}
    }} &
    \fcolorbox{{GrisBorde}}{{white}}{{%
      \begin{{minipage}}[c]{{2.35cm}}
        \centering\vspace{{1.5pt}}
        \qrcode[height=16mm]{{{web_url}}}\\[2.5pt]
        {{\dinfont\fontsize{{9}}{{9.5}}\selectfont\color{{GrisGu}}{web_domain}}}
        \vspace{{1pt}}
      \end{{minipage}}
    }}
  \end{{tabularx}}}}
\end{{trucoTaller}}

\SubHead{{SISTEMA VISUAL TRICOLOR DE TALLER}}
\noindent{{\setlength{{\parskip}}{{0pt}}%
\begin{{tabularx}}{{\textwidth}}{{@{{}} X @{{\hspace{{3mm}}}} X @{{\hspace{{3mm}}}} X @{{}}}}
  \begin{{tcolorbox}}[colback=GrisFondo, colframe=AmarilloMaiz, boxrule=0.6pt, leftrule=4pt, arc=2pt, left=6pt, right=6pt, top=5pt, bottom=5pt, height=2.45cm]
    {{\dinfont\fontsize{{11}}{{12}}\selectfont\color{{GrisGu}}AMARILLO MAÍZ MATE}}\\[2pt]
    {{\footnotesize Siluetas de herramientas manuales, kit de 3 vinilos para la caja MoKo, brocas \textbf{{MADERA}} y puntas \textbf{{PLANO / TORX}}.}}
  \end{{tcolorbox}} &
  \begin{{tcolorbox}}[colback=GrisFondo, colframe=GrisGu, boxrule=0.6pt, leftrule=4pt, arc=2pt, left=6pt, right=6pt, top=5pt, bottom=5pt, height=2.45cm]
    {{\dinfont\fontsize{{11}}{{12}}\selectfont\color{{GrisGu}}BLANCO MATE}}\\[2pt]
    {{\footnotesize Cabecera \textbf{{CARLOS}}, calibres (\textbf{{6-7}} a \textbf{{14-15}}, \textbf{{5M}}), rótulos \textbf{{LÁPICES / PEQ. HERR.}}, brocas \textbf{{METAL}} y \textbf{{PZ1/PZ2}}.}}
  \end{{tcolorbox}} &
  \begin{{tcolorbox}}[colback=GrisFondo, colframe=RojoTaller, boxrule=0.6pt, leftrule=4pt, arc=2pt, left=6pt, right=6pt, top=5pt, bottom=5pt, height=2.45cm]
    {{\dinfont\fontsize{{11}}{{12}}\selectfont\color{{RojoTaller}}ROJO MATE}}\\[2pt]
    {{\footnotesize Cabecera \textbf{{EL TALLER DE}}, brocas \textbf{{HORMIGÓN}} y puntas \textbf{{PH1 / PH2}} para identificación instantánea.}}
  \end{{tcolorbox}}
\end{{tabularx}}}}

% ==============================================================================
% PÁGINA 4 — PASO 1: DISEÑO LIBRE Y TALADRADO DE LOS PANELES
% ==============================================================================
\newpage
\SectionHeader{{PASO 1}}{{DISEÑO LIBRE Y TALADRADO DE LOS PANELES (¡SIN AGUJEROS!)}}

{{\small \textbf{{Diseña tu distribución antes de taladrar:}} Prueba primero tu reparto a escala 1:1 en \textbf{{\color{{RojoTaller}}{web_domain}}} (donde podrás imprimir la \textbf{{Hoja de Cotas en cm}} de tu diseño) o presenta los soportes y herramientas reales sobre los 4 tableros en una mesa dejando \textbf{{1 cm ({gap_mm} mm)}} entre ellos. \textit{{Cuando tengas clara tu disposición, marca con lápiz y pasa al taladro.}}}}

\vspace{{1.5mm}}
\noindent
\begin{{tcolorbox}}[colback=white, colframe=GrisBorde, boxrule=0.8pt, arc=2pt, left=2pt, right=2pt, top=2pt, bottom=2pt]
  \centering
  \includegraphics[width=0.92\textwidth]{{../manual/figures/fig_02_cotas_taladrado.pdf}}
\end{{tcolorbox}}

\SubHead{{1.1 LOS 16 TALADROS DE ESQUINA (PARA COLGAR EN PARED)}}
{{\small
\begin{{enumerate}}
  \item En cada uno de los 4 tableros ({pw_cm} $\times$ {ph_cm} cm), mide \textbf{{{inset_cm} cm ({inset_mm} mm)}} desde el borde lateral y \textbf{{{inset_cm} cm ({inset_mm} mm)}} desde el borde superior/inferior en las 4 esquinas.
  \item Haz los 16 agujeros pasantes con \textbf{{broca de madera Ø {drill_d} mm}} (con punta centradora y \textbf{{SIN percutor}}).
  \item \textbf{{Excepción arriba en el panel de taladros:}} Si eliges la \textit{{Opción A}} (rejilla enrasada arriba en $y = {y_top_mm}$ mm), \textbf{{no taladres las 2 esquinas superiores a {inset_cm} cm}}: los colisos exteriores de la rejilla son más abiertos (\textbf{{{y_outer_range}}}, a ~1,85--2,35 cm del borde) y se marcan usando la rejilla real como plantilla.
\end{{enumerate}}}}

\SubHead{{1.2 MARCADO Y TALADRADO DE LA REJILLA DE 4 TALADROS ({yw_cm} $\times$ {yh_cm} CM)}}
{{\small
\begin{{enumerate}}
  \item \textbf{{Margen lateral ({y_margin} mm/lado):}} La rejilla mide {yw_cm} cm y el tablero {pw_cm} cm. Céntrala cuidadosamente y \textbf{{marca siempre con lápiz a través de sus 4 colisos reales}} (2 exteriores separados \textbf{{{y_outer_range}}} + 2 centrales).
  \item \textbf{{Opción A (Enrasada arriba en $y = {y_top_mm}$ mm):}} Haz guía fina (\textbf{{Ø 2,5--3 mm}}) y pasante (\textbf{{Ø 5,5 mm}}) en los 4 colisos. En el Paso 3, los \textbf{{2 tirafondos largos de pared (Bolsa A)}} atravesarán los 2 colisos exteriores sujetando rejilla + tablero directos al muro, reforzados con \textbf{{2 pasantes centrales M5$\times$25 (Bolsa C)}}.
  \item \textbf{{Opción B (A cualquier otra altura):}} Haz los 4 taladros pasantes de \textbf{{Ø 5,5 mm}} y fija los 4 colisos con los 4 pasantes \textbf{{M5$\times$25}} + arandela ancha + tuerca M5 de la \textbf{{Bolsa C}}.
\end{{enumerate}}}}

\vspace{{1.5mm}}
\begin{{trucoTaller}}[TRUCO DE CARPINTERO: TALADRAR MELAMINA SIN DESCONCHARLA]
  {{\small Para evitar astillas en la melamina Gris Gu, usa siempre el \textbf{{método «sándwich»}}: (1) pega \textbf{{cinta de carrocero (Bolsa E)}} por delante y por detrás, (2) apoya firme un \textbf{{retal de madera mártir}} debajo de la salida de la broca, (3) usa \textbf{{broca de madera con punta centradora}} a velocidad media y \textbf{{NUNCA actives el percutor}}.}}
\end{{trucoTaller}}

% ==============================================================================
% PÁGINA 5 — PASO 2: MONTAJE MODULAR DE SOPORTES EN MESA
% ==============================================================================
\newpage
\SectionHeader{{PASO 2}}{{MONTAJE MODULAR DE SOPORTES EN MESA (ANTES DE COLGAR)}}

{{\small Monta ahora todos los accesorios con los paneles apoyados en horizontal sobre una mesa: trabajarás con total precisión antes de colgarlos.}}

\vspace{{1.5mm}}
\noindent
\begin{{tcolorbox}}[colback=white, colframe=GrisBorde, boxrule=0.8pt, arc=2pt, left=2pt, right=2pt, top=2pt, bottom=2pt]
  \centering
  \includegraphics[width=0.94\textwidth]{{../manual/figures/fig_03_montaje_mesa_secciones.pdf}}
\end{{tcolorbox}}

\vspace{{0.8mm}}
\begin{{alertaRoja}}[¡STOP! PELIGRO ESPESOR {thick_mm} MM — USA EXCLUSIVAMENTE LOS TORNILLOS DE LA BOLSA D]
  {{\small Los tableros tienen \textbf{{{thick_mm} mm de espesor}}. Los tornillos incluidos en las cajas originales de las barras magnéticas y del portadestornilladores PARFCO son \textbf{{DEMASIADO LARGOS}}: si los atornillas, \textbf{{atravesarán la madera por detrás}}, astillarán el tablero y rayarán la pared.
  \textbf{{Descártalos inmediatamente}} y usa \textbf{{EXCLUSIVAMENTE los 34 tirafondos cortos de 4$\times$16 mm de la BOLSA D}}.}}
\end{{alertaRoja}}

\SubHead{{2.1 REJILLA DE 4 TALADROS YEABETT (BOLSA C)}}
{{\small
\begin{{itemize}}
  \item \textbf{{Opción A (enrasada arriba):}} Pre-monta \textbf{{2 tornillos pasantes M5$\times$25 mm}} en los \textbf{{2 colisos centrales}} con \textbf{{arandela de ala ancha + tuerca M5 trasera (Bolsa C)}}. Deja sin tornillo los 2 colisos exteriores ({y_outer_range}) para pasar los tirafondos de pared en el Paso 3.
  \item \textbf{{Opción B (altura independiente):}} Fija los \textbf{{4 colisos}} con los 4 pasantes \textbf{{M5$\times$25 mm}} + arandela ancha + tuerca M5 (\textbf{{Bolsa C}}). Aprieta firme con llave de 8 mm sin aplastar la melamina.
\end{{itemize}}}}

\SubHead{{2.2 BARRAS MAGNÉTICAS ({magbar_w_cm} $\times$ {magbar_h_cm} CM) Y PARFCO ({parfco_w_cm} CM)}}
{{\small
\begin{{itemize}}
  \item \textbf{{Zona magnética útil ({magbar_act_cm} cm):}} Cada barra mide {magbar_w_cm} cm en total y el imán activo ocupa los \textbf{{{magbar_act_cm} cm centrales}} (las orejetas laterales de {magbar_ear_cm} cm alojan los agujeros de fijación y no imantan). Centra las herramientas dentro de esa franja.
  \item \textbf{{Fijación firme con tirafondos 4$\times$16 mm (Bolsa D):}} Si vas a colocar la silueta de las 5 llaves fijas bajo una barra, \textbf{{pega el vinilo primero}}. Marca solo un picotazo guía superficial, opcionalmente pega una tira de \textbf{{cinta de doble cara extrafuerte (Bolsa E)}} en el dorso plano de cada barra para absorber tirones secos, y atornilla con los \textbf{{4$\times$16 mm (Bolsa D)}} dando el \textbf{{último apriete a mano}} (para no pasar de rosca el aglomerado).
\end{{itemize}}}}

\SubHead{{2.3 CAJA ORGANIZADORA MoKo ({moko_w_mm} $\times$ {moko_h_mm} MM) E IMANES ATORNILLABLES}}
{{\small
\begin{{itemize}}
  \item \textbf{{Fijación a la melamina (Bolsa E):}} La caja MoKo \textbf{{ya trae instalados sus vinilos sobre el plástico}} (\textbf{{LÁPICES / PEQUEÑAS HERRAMIENTAS}} en el bolsillo de {moko_fr_cm} cm y la mitad inferior de los útiles en el respaldo de {moko_up_cm} cm). Limpia con alcohol la trasera plana y la melamina, cubre el dorso con varias tiras verticales de \textbf{{cinta de doble cara extrafuerte (Bolsa E)}} y presiona firme durante 30 segundos.
  \item \textbf{{Coronación superior en madera (ya preparada con Transfer Tape):}} Una vez fijada la caja, toma del sobre la \textbf{{mitad superior de las siluetas MoKo}} (que ya trae la lámina transparente pegada encima), retira su papel blanco trasero, alinéala a ras sobre el canto superior de la caja para completar los dibujos, frota fuerte y retira el plástico transparente (guárdalo: es reutilizable).
  \item \textbf{{Puntos magnéticos sueltos ({zalati_cnt} imanes, Bolsa D):}} Atornilla cualquiera de los \textbf{{{zalati_cnt} imanes avellanados}} con un tirafondo corto (\textbf{{Bolsa D}}, apretando suave a mano) para crear soportes de puntas/llaves o topes anti-balanceo bajo herramientas largas.
\end{{itemize}}}}

% ==============================================================================
% PÁGINA 6 — PASO 3: COLGADO Y NIVELACIÓN EN PARED
% ==============================================================================
\newpage
\SectionHeader{{PASO 3}}{{COLGADO Y NIVELACIÓN EN LA PARED}}

Con los soportes ya fijados en mesa, llega el momento de colgar los 4 paneles. Pide ayuda a una segunda persona para sujetar cada tablero mientras marcas y atornillas: tardaréis la mitad y quedará nivelado al milímetro.

\vspace{{2mm}}
\noindent
\begin{{tcolorbox}}[colback=white, colframe=GrisBorde, boxrule=0.8pt, arc=2pt, left=3pt, right=3pt, top=3pt, bottom=3pt]
  \centering
  \includegraphics[width=\textwidth]{{../manual/figures/fig_04_colgado_pared_separadores.pdf}}
\end{{tcolorbox}}

\SubHead{{SECUENCIA DE INSTALACIÓN EN 5 PASOS}}
\begin{{enumerate}}[leftmargin=16pt, itemsep=3.0pt, topsep=1.5pt, partopsep=0pt]
  \item \textbf{{Nivela y presenta el primer tablero:}} Empieza por el extremo izquierdo o derecho. Coloca el \textbf{{nivel de burbuja}} sobre el canto superior, ajústalo hasta clavar la burbuja y marca en la pared los 4 puntos a través de los agujeros de las esquinas.
  \item \textbf{{Taladra la pared e inserta los tacos (Bolsa A):}} Retira el tablero, taladra la pared con \textbf{{broca de pared/hormigón Ø {wall_d} mm}} (aquí sí puedes usar percutor si es ladrillo u hormigón) e introduce al ras los \textbf{{tacos multimaterial Fischer DuoPower {wall_d}$\times${wall_l} mm (Bolsa A)}}.
  \item \textbf{{Coloca las 16 tuercas espaciadoras traseras de {spacer_mm} mm (0,8 cm, Bolsa B):}} Antes de apretar los tirafondos largos \textbf{{5$\times$60 / 5$\times$70 mm (Bolsa A)}}, intercala una \textbf{{tuerca espaciadora de {spacer_mm} mm (Bolsa B)}} entre la espalda del tablero y la pared en cada una de las 16 esquinas. Esta cámara trasera de 0,8 cm deja holgura para las \textbf{{tuercas traseras M5}} de la rejilla de taladros sin rozar el muro; si la irregularidad de la pared hiciese que los pasantes toquen, puedes añadir arandelas para separarlo más o usar pasantes más cortos.
  \item \textbf{{Clava las juntas de {gap_mm} mm (1 cm) sin medir (Bolsa B):}} Para colgar el segundo, tercer y cuarto panel, apoya dos \textbf{{separadores de junta de {gap_mm} mm (Bolsa B)}} contra el canto del panel ya colgado, acerca el siguiente tablero hasta hacer tope, enrasa el borde superior con el nivel de burbuja y marca los 4 taladros en la pared.
  \item \textbf{{Panel de taladros y tapatornillos finales (Bolsa A):}} Si montaste la rejilla arriba del todo (\textit{{Opción A}}), haz pasar los \textbf{{2 tirafondos superiores de pared (Bolsa A)}} a través de los 2 colisos exteriores ({y_outer_range}) de la rejilla + tablero + separador trasero directo a los tacos Fischer {wall_d}$\times${wall_l}. Por último, encaja a presión los \textbf{{16 tapatornillos gris antracita (Bolsa A)}} para ocultar todas las cabezas.
\end{{enumerate}}

\vspace{{1.5mm}}
\begin{{trucoTaller}}[TRUCO PARA QUE LOS SEPARADORES TRASEROS NO SE CAIGAN AL COLGAR]
  Sujetar una tuerca/arandela separadora detrás del tablero mientras aciertas en el taco puede desesperar a cualquiera. \textbf{{Solución rápida:}} pega cada separador trasero (\textbf{{Bolsa B}}) por la cara posterior del tablero centrado sobre su agujero usando una pequeña tira de \textbf{{cinta de carrocero (Bolsa E)}}. Así podrás presentar el panel con total comodidad y pasar el tirafondo a la primera sin que se mueva ni uno.
\end{{trucoTaller}}

\vspace{{1.5mm}}
\begin{{alertaRoja}}[VERIFICACIÓN ANTES DE CARGAR LOS TALADROS]
  Una vez atornillado el panel de la rejilla de taladros, comprueba con la mano que todos los tacos Fischer DuoPower {wall_d}$\times${wall_l} han expandido con firmeza y no giran locos. Si la pared fuese de pladur o ladrillo muy hueco, el taco DuoPower se anuda automáticamente al terminar de apretar: notarás un punto claro de resistencia firme.
\end{{alertaRoja}}

% ==============================================================================
% PÁGINA 7 — PASO 4: VINILOS TRICOLOR, TRANSFER TAPE, GANCHOS Y TRUCOS PRO
% ==============================================================================
\newpage
\SectionHeader{{PASO 4}}{{VINILOS TRICOLOR, TRANSFER TAPE Y TRUCOS DE COLGADO}}

{{\small Con los 4 paneles colgados y nivelados, llega el toque final: vestir tu taller con el \textbf{{SOBRE VINILOS}} y colocar los ganchos de la \textbf{{Bolsa F}} a la medida de tus herramientas.}}

\SubHead{{4.1 QUÉ INCLUYE TU SOBRE DE VINILOS TRICOLOR}}
{{\small El \textbf{{SOBRE VINILOS}} incluye todas las piezas ya cortadas y peladas en vinilo permanente mate listas para colocar (solo los vinilos sobre la propia caja MoKo vienen ya colocados):
\begin{{itemize}}
  \item \textbf{{Rótulo «EL TALLER DE CARLOS» y coronación MoKo (muestra preparada):}} El título (\textbf{{\color{{RojoTaller}}EL TALLER DE}} + \textbf{{CARLOS}}) viene listo para pegarlo en el panel que elijas (céntralo arriba a 1,4 cm del borde superior, dejando 6 mm entre líneas). La \textbf{{coronación superior de la caja MoKo}} ya trae un trozo de \textbf{{Transfer Tape puesto encima}} como muestra lista para despegar y pegar.
  \item \textbf{{Siluetas y calibres (Amarillo Maíz y Blanco Mate):}} Martillo, \textbf{{juego de 4 espátulas}} (15 $\times$ 18 cm), llave inglesa, alicates, tijeras de electricista, flexómetro (\textbf{{5M}}) y juego de 5 llaves fijas con sus medidas (\textbf{{6-7 · 8-9 · 10-11 · 12-13 · 14-15}}).
  \item \textbf{{Código tricolor de identificación rápida:}} Etiquetas de brocas \textbf{{\color{{RojoTaller}}HORMIGÓN (Rojo)}} · \textbf{{\color{{AmarilloOscuro}}MADERA (Amarillo)}} · \textbf{{METAL (Blanco)}}, y guía de destornilladores \textbf{{\color{{AmarilloOscuro}}PLANO / TORX}} · \textbf{{\color{{RojoTaller}}PH1 / PH2}} · \textbf{{PZ1 / PZ2}}.
  \item \textbf{{Tus herramientas a medida (Tarjetón Vale):}} El tarjetón del Vale incluido en tu kit es para \textbf{{encargar las siluetas de las herramientas que tú tengas}}, indicando el \textbf{{tipo y su tamaño exacto}} para diseñarlas a escala 1:1 (\textit{{ejemplos: cúters, pistola de silicona, sierra de arco, llaves Allen, sargentos o cualquier otra}}).
\end{{itemize}}}}

\SubHead{{4.2 CÓMO USAR LAS ESPÁTULAS DEL KIT Y REUTILIZAR LA CINTA TRANSPORTADORA}}
{{\small
\begin{{enumerate}}
  \item \textbf{{Limpia la superficie:}} Pasa un paño con un poco de alcohol por la melamina Gris Gu para eliminar polvo y grasa. Deja secar 1 minuto.
  \item \textbf{{Siluetas de una pieza vs. rótulos con letras sueltas:}} Las siluetas enteras (martillo, espátulas, llave inglesa, alicates, tijeras...) se despegan y pegan como una pegatina normal. Para \textbf{{«EL TALLER DE CARLOS»}} y piezas con \textbf{{letras o números sueltos}} (brocas, destornilladores, calibres), corta a medida del \textbf{{trozo grande de Transfer Tape nuevo}} del sobre —o reutiliza el de la coronación MoKo—: pégalo sobre el vinilo como viste en la muestra, pasa la \textbf{{espátula amarilla pequeña (8 cm)}} para transferirlo, retira el papel blanco y llévalo al panel.
  \item \textbf{{Frota con la espátula y retira a 180° (¡reutilizable!):}} Presenta el vinilo en el tablero y \textbf{{pasa con firmeza la espátula amarilla del centro hacia los bordes}} para sacar el aire y fijar el adhesivo a la textura mate (\textit{{si frotas directo sobre un vinilo sin Transfer Tape, pon un paño fino o cinta de carrocero en el filo para no marcarlo}}). Retira el Transfer Tape \textbf{{doblándolo casi 180° rasante a la madera}} y guarda la tira transparente para el siguiente rótulo.
\end{{enumerate}}}}

\SubHead{{4.3 COLGADO DE LAS 4 ESPÁTULAS, ALCAYATAS Y GANCHOS (BOLSA F)}}
{{\small En la \textbf{{Bolsa F}} tienes \textbf{{14 alcayatas}} (\textbf{{10 de 3,5$\times$40 mm}} y \textbf{{4 largas de 4,5$\times$60 mm}}), \textbf{{10 hembrillas abiertas}} (\textbf{{6 de 4$\times$30 mm}} y \textbf{{4 de 5$\times$40 mm}}) y \textbf{{3 ganchos de aluminio}} (hasta 1 kg):
\begin{{itemize}}
  \item \textbf{{Alcayatas y hembrillas:}} Haz guía previa (\textbf{{Ø 2--2,5 mm}}, máx. 12 mm de fondo, \textbf{{sin atravesar}}) y enróscalas a mano controlando que penetren solo \textbf{{13--15 mm}} en el tablero (especialmente en las de 4,5$\times$60 mm y 5$\times$40 mm, para no asomar por detrás).
  \item \textbf{{3 ganchos de aluminio y juego de 4 espátulas:}} Pega los ganchos de aluminio y asegúralos con sus \textbf{{3 tirafondos finos de 3$\times$15 mm (incluidos en la propia Bolsa F)}}. Para colgar las \textbf{{4 espátulas (8 a 15 $\times$ 18 cm)}} tras pegar tus vinilos, coloca su silueta amarilla y cuélgalas \textbf{{las 4 juntas de mayor a menor}} en una alcayata de 4,5$\times$60 mm (o hembrilla) centrada en el agujero del mango.
\end{{itemize}}}}

\vspace{{2.5mm}}
\begin{{trucoTaller}}[TRUCOS DE TALLER Y TOPES MAGNÉTICOS (BOLSA D)]
  {{\small
  \begin{{itemize}}
    \item \textbf{{Topes magnéticos anti-balanceo:}} Atornilla un \textbf{{imán de neodimio (Bolsa D)}} a la altura de la hoja de la sierra o de la cuna metálica de la pistola de silicona para que hagan «clic» y no oscilen al colgarlas (la pistola también encaja en una ranura de la rejilla de taladros).
    \item \textbf{{Pista magnética útil ({magbar_act_cm} cm):}} Agrupa las herramientas metálicas en los \textbf{{{magbar_act_cm} cm centrales}} de cada barra de {magbar_w_cm} cm (los extremos de {magbar_ear_cm} cm son orejetas de atornillado sin imán).
    \item \textbf{{Cúters, tijeras y llaves Allen:}} Dos alcayatas cortas sujetan cada cúter en horizontal; las tijeras de electricista cuelgan \textbf{{cerradas boca abajo}}; un estuche plegable de llaves Allen se imanta entero junto a las 5 llaves fijas (\textbf{{6-7}} a \textbf{{14-15}}).
  \end{{itemize}}}}
\end{{trucoTaller}}

\end{{document}}
"""
    return tex


def build_vale_standalone_latex(cfg: dict[str, Any]) -> str:
    """Generate the standalone 1-page A4 Vale PDF source for heavy cardstock print-shop printing."""
    panels = cfg["panels"]
    tot_w_cm = _es_num(float(panels["total_width_mm"]) / 10.0, 1)
    ph_cm = _es_num(float(panels["height_mm"]) / 10.0, 0)
    thick_mm = _es_num(float(panels["thickness_mm"]), 0)
    web_domain = _tex_escape(str(cfg["project"].get("web_domain", "taller.kidux.org")))
    web_url = str(cfg["project"].get("web_url", f"https://{web_domain}"))

    preamble = _common_manual_preamble(tot_w_cm, ph_cm, thick_mm)
    vale_page = _build_vale_page_body(
        web_domain, web_url, "TARJETÓN PARA CARLOS · IMPRIMIR EN CARTULINA 200–250 G"
    )
    return rf"""% ==============================================================================
% EL TALLER DE CARLOS — Tarjetón Suelto del Vale (1 Página A4 · Cartulina)
% ==============================================================================
{preamble}
\begin{{document}}
{vale_page}
\end{{document}}
"""


def _brother_half_label_tikz(
    x0: float,
    y0: float,
    w: float,
    h: float,
    bag: dict[str, Any],
    is_warning: bool = False,
) -> str:
    """Render one crisp B&W high-contrast half-quadrant label (~92.5 x 63-66 mm) in TikZ mm coords."""
    x1 = x0 + w
    y1 = y0 + h
    xc = (x0 + x1) / 2.0
    code = _tex_escape(bag["code"])
    title = _tex_escape(bag["title"])
    usage = _tex_escape(bag["usage_step"])

    bullets = "\n".join(rf"\item {_tex_escape(it)}" for it in bag["items"])
    hdr_h = 11.2

    if is_warning:
        warn_y0 = y0 + hdr_h + 1.4
        warn_h = 8.4
        body_y = warn_y0 + warn_h + 1.6
        warn_block = rf"""
  \draw[black, line width=1.4pt] ({x0 + 2.0:.2f}, {warn_y0:.2f}) rectangle ({x1 - 2.0:.2f}, {warn_y0 + warn_h:.2f});
  \fill[black] ({x0 + 2.0:.2f}, {warn_y0:.2f}) rectangle ({x0 + 13.5:.2f}, {warn_y0 + warn_h:.2f});
  \node[anchor=center, text=white] at ({x0 + 7.75:.2f}, {warn_y0 + warn_h / 2.0:.2f}) {{\dinfont\fontsize{{9}}{{9.5}}\selectfont ¡STOP!}};
  \node[anchor=west, text=black] at ({x0 + 14.8:.2f}, {warn_y0 + warn_h / 2.0:.2f}) {{\dinfont\fontsize{{9.2}}{{9.8}}\selectfont MÁX. 16 MM · NO USAR TORNILLOS LARGOS}};"""
    else:
        body_y = y0 + hdr_h + 2.0
        warn_block = ""

    return rf"""  % --- {bag['code']} ({x0:.2f},{y0:.2f})..({x1:.2f},{y1:.2f}) ---
  \draw[black, line width=1.1pt] ({x0:.2f}, {y0:.2f}) rectangle ({x1:.2f}, {y1:.2f});
  \fill[black] ({x0:.2f}, {y0:.2f}) rectangle ({x1:.2f}, {y0 + hdr_h:.2f});
  \node[anchor=west, text=white] at ({x0 + 2.6:.2f}, {y0 + 4.3:.2f}) {{\dinfont\fontsize{{15.5}}{{16}}\selectfont {code}}};
  \node[anchor=west, text=white] at ({x0 + 2.6:.2f}, {y0 + 8.8:.2f}) {{\sffamily\bfseries\fontsize{{7.2}}{{7.8}}\selectfont {title}}};
  \node[anchor=east, text=white] at ({x1 - 2.4:.2f}, {y0 + 4.5:.2f}) {{\dinfont\fontsize{{8.2}}{{8.8}}\selectfont EL TALLER DE CARLOS}};{warn_block}
  \node[anchor=north west, inner sep=0pt] at ({x0 + 2.4:.2f}, {body_y:.2f}) {{%
    \begin{{minipage}}{{{w - 4.8:.2f}mm}}
      \begin{{itemize}}[leftmargin=8pt, itemsep=1.2pt, topsep=0pt, parsep=0pt]
        \fontsize{{7.1}}{{8.4}}\selectfont
        {bullets}
      \end{{itemize}}
    \end{{minipage}}
  }};
  \draw[black, line width=0.6pt] ({x0:.2f}, {y1 - 6.2:.2f}) -- ({x1:.2f}, {y1 - 6.2:.2f});
  \node[anchor=west, text=black] at ({x0 + 2.4:.2f}, {y1 - 3.1:.2f}) {{\fontsize{{6.8}}{{7.2}}\selectfont\textbf{{USO:}} {usage}}};
  \node[anchor=east, text=black] at ({x1 - 2.4:.2f}, {y1 - 3.1:.2f}) {{\fontsize{{6.8}}{{7.2}}\selectfont $\square$ OK}};"""


def build_brother_stickers_latex(cfg: dict[str, Any]) -> str:
    """Generate 1-page A4 high-contrast B&W sticker sheet for Brother MFC-L2710DW (`4x 105x148.5 mm`)."""
    st = cfg["sticker_sheet_brother"]
    sw = float(st.get("sheet_width_mm", 210.0))
    sh = float(st.get("sheet_height_mm", 297.0))
    qw = float(st.get("quadrant_width_mm", 105.0))
    qh = float(st.get("quadrant_height_mm", 148.5))
    m_out = float(st.get("safe_outer_margin_mm", 8.0))
    m_seam = float(st.get("safe_seam_margin_mm", 4.5))
    sub_h = float(st.get("sub_cut_height_mm", 74.25))

    web_domain = _tex_escape(str(cfg["project"].get("web_domain", "taller.kidux.org")))
    web_url = str(cfg["project"].get("web_url", f"https://{web_domain}"))

    bags_by_code = {b["code"].strip().upper(): b for b in cfg["kit_bags"]}
    bag_a = bags_by_code["BOLSA A"]
    bag_b = bags_by_code["BOLSA B"]
    bag_c = bags_by_code["BOLSA C"]
    bag_d = bags_by_code["BOLSA D"]
    bag_e = bags_by_code["BOLSA E"]
    bag_f = bags_by_code["BOLSA F"]
    bag_v = bags_by_code["SOBRE VINILOS"]

    # Strict safe bounding boxes inside the 4 quadrants (105 x 148.5 mm):
    # Left col safe X:  m_out .. (qw - m_seam) = 8.0 .. 100.5 mm (w = 92.5 mm)
    # Right col safe X: (qw + m_seam) .. (sw - m_out) = 109.5 .. 202.0 mm (w = 92.5 mm)
    # Top row safe Y:   m_out .. (qh - m_seam) = 8.0 .. 144.0 mm
    # Bot row safe Y:   (qh + m_seam) .. (sh - m_out) = 153.0 .. 289.0 mm
    lx0, lx1 = m_out, qw - m_seam
    rx0, rx1 = qw + m_seam, sw - m_out
    col_w = lx1 - lx0  # 92.5 mm

    ty_top0, ty_top1 = m_out, sub_h - 3.0            # 8.0 .. 71.25 (63.25 mm)
    ty_bot0, ty_bot1 = sub_h + 3.0, qh - m_seam      # 77.25 .. 144.0 (66.75 mm)

    by_mid = qh + sub_h                              # 222.75 mm
    by_top0, by_top1 = qh + m_seam, by_mid - 3.0     # 153.0 .. 219.75 (66.75 mm)
    by_bot0, by_bot1 = by_mid + 3.0, sh - m_out      # 225.75 .. 289.0 (63.25 mm)

    q4_y0, q4_y1 = qh + m_seam, sh - m_out           # 153.0 .. 289.0 (136.0 mm full quadrant)

    # Alphabetical order across the 3 split quadrants (all 6 bags + Sobre Vinilos on 1 sheet):
    # Top-Left:     BOLSA A (top) + BOLSA B (bottom)
    # Top-Right:    BOLSA C (top) + BOLSA D (bottom, with warning bar)
    # Bottom-Left:  BOLSA E (top) + BOLSA F (bottom)
    # Bottom-Right: SOBRE VINILOS (full quadrant)
    card_a = _brother_half_label_tikz(lx0, ty_top0, col_w, ty_top1 - ty_top0, bag_a)
    card_b = _brother_half_label_tikz(lx0, ty_bot0, col_w, ty_bot1 - ty_bot0, bag_b)
    card_c = _brother_half_label_tikz(rx0, ty_top0, col_w, ty_top1 - ty_top0, bag_c)
    card_d = _brother_half_label_tikz(rx0, ty_bot0, col_w, ty_bot1 - ty_bot0, bag_d, is_warning=True)
    card_e = _brother_half_label_tikz(lx0, by_top0, col_w, by_top1 - by_top0, bag_e)
    card_f = _brother_half_label_tikz(lx0, by_bot0, col_w, by_bot1 - by_bot0, bag_f)

    # Bottom-Right Full Quadrant: SOBRE VINILOS + TRANSFER TAPE (92.5 x 136.0 mm)
    v_bullets = "\n".join(rf"\item {_tex_escape(it)}" for it in bag_v["items"])
    vinyl_card = rf"""  % --- SOBRE VINILOS + TRANSFER TAPE FULL QUADRANT ({rx0:.2f},{q4_y0:.2f})..({rx1:.2f},{q4_y1:.2f}) ---
  \draw[black, line width=1.6pt] ({rx0:.2f}, {q4_y0:.2f}) rectangle ({rx1:.2f}, {q4_y1:.2f});
  \fill[black] ({rx0:.2f}, {q4_y0:.2f}) rectangle ({rx1:.2f}, {q4_y0 + 20.0:.2f});
  \node[anchor=west, text=white] at ({rx0 + 3.5:.2f}, {q4_y0 + 7.2:.2f}) {{\dinfont\fontsize{{22}}{{23}}\selectfont SOBRE VINILOS}};
  \node[anchor=west, text=white] at ({rx0 + 3.5:.2f}, {q4_y0 + 14.5:.2f}) {{\sffamily\bfseries\fontsize{{8.4}}{{9.0}}\selectfont Pack Tricolor Permanente + Transfer Tape}};
  \draw[black, line width=1.1pt] ({rx0 + 3.0:.2f}, {q4_y0 + 23.0:.2f}) rectangle ({rx1 - 3.0:.2f}, {q4_y0 + 34.5:.2f});
  \node[anchor=center, text=black, align=center] at ({(rx0 + rx1) / 2.0:.2f}, {q4_y0 + 28.75:.2f}) {{%
    \begin{{minipage}}{{84mm}}
      \centering\fontsize{{7.8}}{{9.0}}\selectfont
      \textbf{{3 COLORES MATE:}} Rótulo \textbf{{EL TALLER DE CARLOS}}, siluetas (Amarillo), calibres (Blanco) y acentos (Rojo). \textbf{{¡Incluye Transfer Tape!}}
    \end{{minipage}}
  }};
  \node[anchor=north west, inner sep=0pt] at ({rx0 + 3.5:.2f}, {q4_y0 + 38.0:.2f}) {{%
    \begin{{minipage}}{{{col_w - 7.0:.2f}mm}}
      \begin{{itemize}}[leftmargin=9pt, itemsep=3.0pt, topsep=0pt, parsep=0pt]
        \fontsize{{7.9}}{{9.6}}\selectfont
        {v_bullets}
      \end{{itemize}}
    \end{{minipage}}
  }};
  % Footer with mini QR to taller.kidux.org + Transfer Tape tip
  \draw[black, line width=0.9pt] ({rx0 + 3.0:.2f}, {q4_y1 - 28.5:.2f}) -- ({rx1 - 3.0:.2f}, {q4_y1 - 28.5:.2f});
  \node[anchor=west, text=black] at ({rx0 + 3.5:.2f}, {q4_y1 - 17.5:.2f}) {{%
    \begin{{minipage}}{{63mm}}
      \fontsize{{7.5}}{{9.0}}\selectfont
      \textbf{{CONSEJO DE PEGADO (PASO 4):}}\\
      Limpia con alcohol, frota fuerte con la espátula amarilla del kit y retira el Transfer Tape doblado a 180°.\\
      Prueba tu diseño 1:1 en \textbf{{{web_domain}}}.
    \end{{minipage}}
  }};
  \node[anchor=center] at ({rx1 - 13.0:.2f}, {q4_y1 - 18.5:.2f}) {{\qrcode[height=15.5mm]{{{web_url}}}}};
  \node[anchor=center, text=black] at ({rx1 - 13.0:.2f}, {q4_y1 - 8.5:.2f}) {{\dinfont\fontsize{{7.6}}{{8.0}}\selectfont {web_domain}}};
  \fill[black] ({rx0:.2f}, {q4_y1 - 6.2:.2f}) rectangle ({rx1:.2f}, {q4_y1:.2f});
  \node[anchor=west, text=white] at ({rx0 + 3.2:.2f}, {q4_y1 - 3.1:.2f}) {{\fontsize{{7.2}}{{7.6}}\selectfont\textbf{{USO:}} Paso 4 (Personalización libre)}};
  \node[anchor=east, text=white] at ({rx1 - 3.2:.2f}, {q4_y1 - 3.1:.2f}) {{\dinfont\fontsize{{8.2}}{{8.6}}\selectfont EL TALLER DE CARLOS}};"""

    # Sub-cut dashed lines & scissor marks strictly INSIDE each split quadrant (never touching outer 8 mm or center seams!)
    cut_marks = rf"""  % --- Marcas de corte con tijera a 74.25 mm en los 3 cuadrantes partidos ---
  % Cuadrante Sup-Izq (y = {sub_h:.2f} mm)
  \draw[black, dashed, line width=0.75pt] ({lx0:.2f}, {sub_h:.2f}) -- ({lx1:.2f}, {sub_h:.2f});
  \node[fill=white, inner sep=1.2pt, text=black] at ({lx0 + 13.0:.2f}, {sub_h:.2f}) {{\fontsize{{6.4}}{{6.8}}\selectfont $\blacktriangleright$ CORTAR POR AQUÍ}};
  \node[fill=white, inner sep=1.2pt, text=black] at ({lx1 - 8.5:.2f}, {sub_h:.2f}) {{\fontsize{{6.4}}{{6.8}}\selectfont $\blacktriangleleft$}};
  % Cuadrante Sup-Der (y = {sub_h:.2f} mm)
  \draw[black, dashed, line width=0.75pt] ({rx0:.2f}, {sub_h:.2f}) -- ({rx1:.2f}, {sub_h:.2f});
  \node[fill=white, inner sep=1.2pt, text=black] at ({rx0 + 13.0:.2f}, {sub_h:.2f}) {{\fontsize{{6.4}}{{6.8}}\selectfont $\blacktriangleright$ CORTAR POR AQUÍ}};
  \node[fill=white, inner sep=1.2pt, text=black] at ({rx1 - 8.5:.2f}, {sub_h:.2f}) {{\fontsize{{6.4}}{{6.8}}\selectfont $\blacktriangleleft$}};
  % Cuadrante Inf-Izq (y = {by_mid:.2f} mm)
  \draw[black, dashed, line width=0.75pt] ({lx0:.2f}, {by_mid:.2f}) -- ({lx1:.2f}, {by_mid:.2f});
  \node[fill=white, inner sep=1.2pt, text=black] at ({lx0 + 13.0:.2f}, {by_mid:.2f}) {{\fontsize{{6.4}}{{6.8}}\selectfont $\blacktriangleright$ CORTAR POR AQUÍ}};
  \node[fill=white, inner sep=1.2pt, text=black] at ({lx1 - 8.5:.2f}, {by_mid:.2f}) {{\fontsize{{6.4}}{{6.8}}\selectfont $\blacktriangleleft$}};"""

    # Page 2 — Top-Left Full Quadrant ONLY (leaving the other 3 quadrants 100% blank/reusable!):
    # Master Box Lid Sticker ("CONTENIDO DE LA CAJA: SOPORTES + BOLSAS A-F")
    b_y0, b_y1 = m_out, qh - m_seam  # 8.0 .. 144.0 (136.0 mm full quadrant, width 92.5 mm)
    box_bags_lines = "\n".join(
        rf"\item[$\square$] \textbf{{{_tex_escape(b['code'])}:}} {_tex_escape(b['title'])} {{\fontsize{{6.4}}{{7.4}}\selectfont · {_tex_escape(b['usage_step'])}}}"
        for b in cfg["kit_bags"]
        if b["code"].strip().upper() != "SOBRE VINILOS"
    )
    box_card = rf"""  % --- ETIQUETA TAPA DE CAJA PRINCIPAL ({lx0:.2f},{b_y0:.2f})..({lx1:.2f},{b_y1:.2f}) ---
  \draw[black, line width=1.6pt] ({lx0:.2f}, {b_y0:.2f}) rectangle ({lx1:.2f}, {b_y1:.2f});
  \fill[black] ({lx0:.2f}, {b_y0:.2f}) rectangle ({lx1:.2f}, {b_y0 + 21.5:.2f});
  \node[anchor=west, text=white] at ({lx0 + 3.4:.2f}, {b_y0 + 4.4:.2f}) {{\dinfont\fontsize{{8.8}}{{9.2}}\selectfont SISTEMA MODULAR DE TALLER · 161,8 $\times$ 80 CM · ESCALA 1:1}};
  \node[anchor=west, text=white] at ({lx0 + 3.2:.2f}, {b_y0 + 11.8:.2f}) {{\dinfont\fontsize{{20.5}}{{21}}\selectfont EL TALLER DE CARLOS}};
  \node[anchor=west, text=white] at ({lx0 + 3.4:.2f}, {b_y0 + 17.8:.2f}) {{\sffamily\bfseries\fontsize{{7.5}}{{8.2}}\selectfont CAJA DE SOPORTES, ÚTILES Y TORNILLERÍA (BOLSAS A--F)}};

  % Sección 1: Soportes y útiles físicos sueltos en la caja
  \fill[black] ({lx0 + 2.8:.2f}, {b_y0 + 23.8:.2f}) rectangle ({lx1 - 2.8:.2f}, {b_y0 + 28.8:.2f});
  \node[anchor=west, text=white] at ({lx0 + 4.4:.2f}, {b_y0 + 26.3:.2f}) {{\dinfont\fontsize{{9.2}}{{9.6}}\selectfont 1. SOPORTES Y ÚTILES INCLUIDOS EN ESTA CAJA}};
  \node[anchor=north west, inner sep=0pt] at ({lx0 + 3.4:.2f}, {b_y0 + 30.6:.2f}) {{%
    \begin{{minipage}}{{{col_w - 6.8:.2f}mm}}
      \begin{{itemize}}[leftmargin=10pt, itemsep=1.5pt, topsep=0pt, parsep=0pt]
        \fontsize{{7.3}}{{8.6}}\selectfont
        \item[$\square$] \textbf{{1x Rejilla 4 taladros}} (acero negro, 39 $\times$ 4,5 cm · fondo 19 cm)
        \item[$\square$] \textbf{{1x Portadestornilladores PARFCO}} (acero negro, 35 cm · 25 agujeros)
        \item[$\square$] \textbf{{3x Barras magnéticas}} (31 $\times$ 2,2 cm · pista magnética 24,5 cm)
        \item[$\square$] \textbf{{1x Caja organizadora MoKo}} (12,5 $\times$ 12 cm · vinilos ya instalados)
        \item[$\square$] \textbf{{1x Juego de 4 espátulas plásticas}} (8 a 15 $\times$ 18 cm)
      \end{{itemize}}
    \end{{minipage}}
  }};

  % Sección 2: Las 6 bolsas clasificadas dentro de la caja
  \fill[black] ({lx0 + 2.8:.2f}, {b_y0 + 61.5:.2f}) rectangle ({lx1 - 2.8:.2f}, {b_y0 + 66.5:.2f});
  \node[anchor=west, text=white] at ({lx0 + 4.4:.2f}, {b_y0 + 64.0:.2f}) {{\dinfont\fontsize{{9.2}}{{9.6}}\selectfont 2. BOLSAS DE TORNILLERÍA Y FIJACIÓN (BOLSAS A--F)}};
  \node[anchor=north west, inner sep=0pt] at ({lx0 + 3.4:.2f}, {b_y0 + 68.3:.2f}) {{%
    \begin{{minipage}}{{{col_w - 6.8:.2f}mm}}
      \begin{{itemize}}[leftmargin=10pt, itemsep=1.6pt, topsep=0pt, parsep=0pt]
        \fontsize{{7.1}}{{8.4}}\selectfont
        {box_bags_lines}
      \end{{itemize}}
    \end{{minipage}}
  }};

  % Pie con QR + recordatorio de tableros y carpeta
  \draw[black, line width=0.8pt] ({lx0 + 2.8:.2f}, {b_y1 - 28.0:.2f}) -- ({lx1 - 2.8:.2f}, {b_y1 - 28.0:.2f});
  \node[anchor=west, text=black] at ({lx0 + 3.4:.2f}, {b_y1 - 17.2:.2f}) {{%
    \begin{{minipage}}{{63.5mm}}
      \fontsize{{7.1}}{{8.5}}\selectfont
      \textbf{{COMPLETAN TU KIT (FUERA DE LA CAJA):}}\\
      $\bullet$ \textbf{{4 Tableros}} Melamina Gris Gu (39,7 $\times$ 80 cm).\\
      $\bullet$ \textbf{{Carpeta}} con Manual, Tarjetón Vale y Vinilos.\\
      Configurador 1:1 en \textbf{{{web_domain}}}.
    \end{{minipage}}
  }};
  \node[anchor=center] at ({lx1 - 12.8:.2f}, {b_y1 - 18.2:.2f}) {{\qrcode[height=15.0mm]{{{web_url}}}}};
  \node[anchor=center, text=black] at ({lx1 - 12.8:.2f}, {b_y1 - 8.4:.2f}) {{\dinfont\fontsize{{7.5}}{{7.9}}\selectfont {web_domain}}};
  \fill[black] ({lx0:.2f}, {b_y1 - 6.2:.2f}) rectangle ({lx1:.2f}, {b_y1:.2f});
  \node[anchor=west, text=white] at ({lx0 + 3.2:.2f}, {b_y1 - 3.1:.2f}) {{\dinfont\fontsize{{8.4}}{{8.8}}\selectfont EDICIÓN REGALO · AMIGO INVISIBLE}};
  \node[anchor=east, text=white] at ({lx1 - 3.2:.2f}, {b_y1 - 3.1:.2f}) {{\dinfont\fontsize{{8.4}}{{8.8}}\selectfont CAJA PRINCIPAL 1/1}};"""

    return rf"""% ==============================================================================
% PEGATINAS BOLSAS Y CAJA A4 (4 x 105 x 148.5 mm) — BROTHER MFC-L2710DW (Láser B/N)
% Hoja 1: Bolsas A-F + Sobre Vinilos | Hoja 2: Etiqueta Caja (3 cuadrantes libres)
% ==============================================================================
\documentclass[10pt,a4paper]{{article}}

\usepackage[a4paper, margin=0mm]{{geometry}}
\usepackage{{fontspec}}
\usepackage[spanish, es-noshorthands]{{babel}}
\usepackage{{xcolor}}
\usepackage{{tikz}}
\usepackage{{enumitem}}
\usepackage{{amssymb}}
\usepackage{{qrcode}}

\setmainfont{{Helvetica Neue}}
\setsansfont{{Helvetica Neue}}
\newfontfamily\dinfont[
  Path=/System/Library/Fonts/Supplemental/,
  BoldFont=DIN Condensed Bold.ttf,
  Ligatures=TeX,
  LetterSpace=3.0
]{{DIN Condensed Bold.ttf}}

\pagestyle{{empty}}
\setlength{{\parindent}}{{0pt}}

\begin{{document}}
\null
\begin{{tikzpicture}}[remember picture, overlay, shift={{(current page.north west)}}, x=1mm, y=-1mm]
{card_a}
{card_b}
{card_c}
{card_d}
{card_e}
{card_f}
{vinyl_card}
{cut_marks}
\end{{tikzpicture}}
\newpage
\null
\begin{{tikzpicture}}[remember picture, overlay, shift={{(current page.north west)}}, x=1mm, y=-1mm]
{box_card}
\end{{tikzpicture}}
\end{{document}}
"""


def _compile_xelatex_job(
    tex_path: Path, output_dir: Path, jobname: str, passes: int = 2
) -> tuple[Path, Path]:
    """Compile `tex_path` into `output_dir/{jobname}.pdf` and return `(pdf_path, log_path)`."""
    for pass_num in range(1, passes + 1):
        proc = subprocess.run(
            [
                XELATEX_BIN,
                "-interaction=nonstopmode",
                "-halt-on-error",
                f"-jobname={jobname}",
                f"-output-directory={output_dir}",
                str(tex_path),
            ],
            cwd=str(tex_path.parent),
            capture_output=True,
            text=True,
        )
        if proc.returncode != 0:
            tail = "\n".join(proc.stdout.splitlines()[-40:])
            raise RuntimeError(
                f"xelatex failed for {jobname} on pass {pass_num} (exit {proc.returncode}):\n{tail}"
            )
    return output_dir / f"{jobname}.pdf", output_dir / f"{jobname}.log"


def _render_pdf_pages_to_png(
    pdf_path: Path, output_dir: Path, prefix: str = "page_", dpi: int = 180
) -> list[Path]:
    """Render every page of `pdf_path` to `{prefix}01.png`, ... via Ghostscript."""
    for stale in output_dir.glob(f"{prefix}*.png"):
        stale.unlink()

    pattern = str(output_dir / f"{prefix}%02d.png")
    subprocess.run(
        [
            GS_BIN,
            "-dNOPAUSE",
            "-dBATCH",
            "-dSAFER",
            "-sDEVICE=png16m",
            f"-r{dpi}",
            f"-sOutputFile={pattern}",
            str(pdf_path),
        ],
        check=True,
        capture_output=True,
    )
    return sorted(output_dir.glob(f"{prefix}*.png"))


def build_manual_pdf(
    cfg: dict[str, Any],
    manual_dir: Path,
    output_manual_dir: Path,
) -> dict[str, Any]:
    """Build all 3 PDFs (8p Manual, 1p Vale cardstock, 1p Brother B&W Stickers) + QA PNGs."""
    manual_dir.mkdir(parents=True, exist_ok=True)
    output_manual_dir.mkdir(parents=True, exist_ok=True)

    # Clean stale lowercase build artifacts on case-insensitive macOS
    for ext in (".pdf", ".aux", ".log"):
        stale = output_manual_dir / f"el_taller_de_carlos_manual{ext}"
        if stale.exists():
            stale.unlink()

    # 1. Main 8-page Print-Shop Manual
    tex_path = manual_dir / "el_taller_de_carlos_manual.tex"
    tex_path.write_text(build_latex_source(cfg), encoding="utf-8")
    manual_pdf, manual_log = _compile_xelatex_job(
        tex_path, output_manual_dir, "EL_TALLER_DE_CARLOS_Manual", passes=2
    )
    manual_pngs = _render_pdf_pages_to_png(
        manual_pdf, output_manual_dir, prefix="page_", dpi=180
    )

    # 2. Standalone 1-page Vale Cardstock PDF + PNG
    vale_tex = manual_dir / "vale_siluetas_carlos_a4.tex"
    vale_tex.write_text(build_vale_standalone_latex(cfg), encoding="utf-8")
    vale_pdf, vale_log = _compile_xelatex_job(
        vale_tex, output_manual_dir, "VALE_SILUETAS_CARLOS_A4", passes=2
    )
    vale_pngs = _render_pdf_pages_to_png(
        vale_pdf, output_manual_dir, prefix="vale_page_", dpi=180
    )

    # 3. Home Brother MFC-L2710DW 1-page B&W 4-quadrant Sticker Sheet PDF + PNG
    brother_name = Path(
        str(cfg["sticker_sheet_brother"]["output_pdf"])
    ).stem
    brother_tex = manual_dir / "pegatinas_bolsas_brother.tex"
    brother_tex.write_text(build_brother_stickers_latex(cfg), encoding="utf-8")
    brother_pdf, brother_log = _compile_xelatex_job(
        brother_tex, output_manual_dir, brother_name, passes=2
    )
    brother_pngs = _render_pdf_pages_to_png(
        brother_pdf, output_manual_dir, prefix="pegatinas_brother_page_", dpi=180
    )

    return {
        "tex_path": tex_path,
        "pdf_path": manual_pdf,
        "log_path": manual_log,
        "png_pages": manual_pngs,
        "vale_pdf": vale_pdf,
        "vale_log": vale_log,
        "brother_pdf": brother_pdf,
        "brother_log": brother_log,
        "brother_pngs": brother_pngs,
    }
