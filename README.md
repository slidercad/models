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
pip install build123d slidercad ocp-vscode
python gridfinity_bin/gridfinity_bin.py
```

To export or run a preset from a model script, pass CLI flags (for example `python gridfinity_bin/gridfinity_bin.py --preset <key> --export stl --no-show`). Files go to the gitignored `exports/` folder.

---

## Model Catalog

| Model | Description | Shared Components & Specs |
| :--- | :--- | :--- |
| [`bottle_caddy`](bottle_caddy/) | Parametric multi-bottle carrier / caddy with optional Gridfinity base and case magnets | [`gridfinity_base`](components/gridfinity_base/), [`magnet_disc`](specs/magnet_disc/) |
| [`c_clip`](c_clip/) | Snap-on mechanical retaining clip for shafts, rods, and filament spools | — |
| [`can_lid`](can_lid/) | Snap-fit reusable lid for beverage, soup, and food cans | [`pull_tab`](components/pull_tab/) |
| [`gridfinity_bin`](gridfinity_bin/) | Parametric Gridfinity storage bin with dividers, scoop, and label lip | [`gridfinity_base`](components/gridfinity_base/), [`gridfinity_label_holder`](components/gridfinity_label_holder/), [`gridfinity_stacking_lip`](components/gridfinity_stacking_lip/), [`magnet_disc`](specs/magnet_disc/) |
| [`magnetic_label`](magnetic_label/) | Parametric magnetic label with recessed/embossed text | [`magnet`](components/magnet/), [`magnet_disc`](specs/magnet_disc/) |
| [`rack_bracket`](rack_bracket/) | Parametric rackmount L-bracket for 19-inch and 10-inch racks | [`equipment_rack`](specs/equipment_rack/) |
| [`rack_panel`](rack_panel/) | Blank or vented rack front panel for 19-inch and 10-inch racks | [`rack_rails`](components/rack_rails/), [`equipment_rack`](specs/equipment_rack/) |
| [`shaft_end_cap`](shaft_end_cap/) | Parametric slip-fit end cap for rods, shafts, and tubing | — |
| [`spacer`](spacer/) | Parametric straight, L-corner, T-shape, and cross spacers for drawers and enclosures | — |

### Shared Components

- [`components/gridfinity_base`](components/gridfinity_base/) — Standard 42 mm-pitch Gridfinity base feet with optional screw holes and magnet pockets sized from [`magnet_disc`](specs/magnet_disc/).
- [`components/gridfinity_label_holder`](components/gridfinity_label_holder/) — Pred-compatible printable label holder shelf with recessed socket, undercut side-tab slots, and support fins.
- [`components/gridfinity_stacking_lip`](components/gridfinity_stacking_lip/) — Continuous concentric Gridfinity top stacking rim.
- [`components/magnet`](components/magnet/) — A disc magnet drawn at the size chosen from [`magnet_disc`](specs/magnet_disc/), for previews and fit checks.
- [`components/pull_tab`](components/pull_tab/) — Flared lift/pull tab with optional hanging hole.
- [`components/rack_rails`](components/rack_rails/) — The two front rails of the rack chosen from [`equipment_rack`](specs/equipment_rack/), with their mounting holes, for previews.

### Shared Specs

A spec describes something real that a model has to fit: a part you bought, or the standard a rack is built to. It is a catalog of complete presets with no geometry and no defaults: a model names the preset it was designed around (`group(MagnetDiscParams, preset="disc_6x2")`) and reads its values, and a component such as `magnet` draws the object. When the presets do not match what you have, measure it and add your own preset to the spec. Every model that uses the spec can then pick it, and correcting it later updates every model preset that names it.

- [`specs/magnet_disc`](specs/magnet_disc/) — Disc magnet size: 2×1, 3×1, 4×2, 5×2, 6×2, 6×3, 8×3, 10×2, 12×3 and 15×2 mm, and 1/4×1/8 in. Models keep their own fit clearance and recess.
- [`specs/equipment_rack`](specs/equipment_rack/) — Equipment rack mounting dimensions: 19-inch EIA-310 with M6 cage nuts or 10-32 / 12-24 threaded rails, and 10-inch. Panel width, hole spacing and heights, rail opening and screw size.

---

## Using Components From Another Library

This library declares `"id": "slidercad_models"` in [`library.json`](library.json), so your own SliderCAD library can import its components by namespace without copying files:

```json
// your-library/library.json
{
  "requires": [
    { "id": "slidercad_models", "source": "github.com/slidercad/models" }
  ]
}
```

```python
from slidercad_models.components.pull_tab import PullTabParams, create_pull_tab
```

---

## Repository Structure

```text
slidercad-models/
├── LICENSE                         # Apache License 2.0
├── README.md
├── AGENTS.md                       # AI coding context for authoring models
├── library.json                    # Import namespace ("slidercad_models")
├── components/                     # Reusable parametric 3D sub-components
├── specs/                          # Shared specifications models read values from
└── <model_name>/                   # Curated parametric models + presets.json
```

---

## License

All models, shared components, and presets in this repository are licensed under the **Apache License, Version 2.0** ([`LICENSE`](LICENSE)). You are free to use, modify, print, and redistribute them for personal or commercial projects.
