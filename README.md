# SliderCAD Models

Official curated library of parametric 3D CAD models built with [`build123d`](https://build123d.readthedocs.io/) for [**SliderCAD**](https://slidercad.com).

Every model is pure, standalone Python using standard `@dataclass` parameters—open it in **SliderCAD** to customize with interactive sliders and export `.stl` / `.step` / `.3mf`, or run any script directly from Python.

---

## Quickstart

### 1. Open in SliderCAD *(Recommended)*

1. Download and launch [**SliderCAD**](https://github.com/slidercad/slidercad).
2. In the onboarding wizard (or **Settings → Libraries**), choose **Download SliderCAD starter models** or add your local clone of this repository.
3. Pick any model from the sidebar, tweak parameters or presets, and export directly to your slicer.

### 2. Run Standalone (Python / `ocp_viewer`)

```bash
pip install build123d ocp-vscode
python models/gridfinity_bin/gridfinity_bin.py
```

Set `EXPORT_STL = True` or `EXPORT_STEP = True` at the top of any model script to export into the gitignored `exports/` folder.

---

## Model Catalog

| Model | Description | Shared Components |
| :--- | :--- | :--- |
| [`bottle_caddy`](models/bottle_caddy/) | Parametric multi-bottle carrier / caddy with optional Gridfinity base | [`gridfinity_base`](components/gridfinity_base/) |
| [`c_clip`](models/c_clip/) | Snap-on mechanical retaining clip for shafts, rods, and filament spools | — |
| [`can_lid`](models/can_lid/) | Snap-fit reusable lid for beverage, soup, and food cans | [`pull_tab`](components/pull_tab/) |
| [`gridfinity_bin`](models/gridfinity_bin/) | Parametric Gridfinity storage bin with dividers, scoop, and label lip | [`gridfinity_base`](components/gridfinity_base/), [`gridfinity_label_holder`](components/gridfinity_label_holder/), [`gridfinity_stacking_lip`](components/gridfinity_stacking_lip/) |
| [`magnetic_label`](models/magnetic_label/) | Parametric magnetic label with recessed/embossed text | — |
| [`rack_bracket`](models/rack_bracket/) | Parametric 19-inch / 10-inch EIA-310 rackmount L-bracket | — |
| [`shaft_end_cap`](models/shaft_end_cap/) | Parametric slip-fit end cap for rods, shafts, and tubing | — |
| [`spacer`](models/spacer/) | Parametric washers, standoffs, and mounting spacers | — |

### Shared Components

- [`components/gridfinity_base`](components/gridfinity_base/) — Standard 42 mm-pitch Gridfinity base feet with optional magnet pockets and screw holes.
- [`components/gridfinity_label_holder`](components/gridfinity_label_holder/) — Pred-compatible printable label holder shelf with recessed socket, undercut side-tab slots, and support fins.
- [`components/gridfinity_stacking_lip`](components/gridfinity_stacking_lip/) — Continuous concentric Gridfinity top stacking rim.
- [`components/pull_tab`](components/pull_tab/) — Flared lift/pull tab with optional hanging hole.

---

## Repository Structure

```text
slidercad-models/
├── LICENSE                         # Apache License 2.0
├── README.md
├── AGENTS.md                       # AI coding context for authoring models
├── utils/
│   ├── params.py                   # Stdlib-only SliderCAD parameter metadata helpers
│   └── runner.py                   # Standalone script preview & export helper
├── components/                     # Reusable parametric 3D sub-components
└── models/                         # Curated parametric models + presets.json
```

---

## License

All models, shared components, presets, and `utils/` helpers in this repository are licensed under the **Apache License, Version 2.0** ([`LICENSE`](LICENSE)). You are free to use, modify, print, and redistribute them for personal or commercial projects.
