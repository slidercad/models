# SliderCAD Models — Authoring & AI Context

This repository contains parametric [`build123d`](https://build123d.readthedocs.io/) 3D CAD models designed for [**SliderCAD**](https://github.com/slidercad/slidercad) and standalone Python execution.

## Model Contract & Conventions

The general authoring rules (model contract, presets, modeling idioms, `build123d` reference) live in the [`build123d` skill](https://github.com/slidercad/slidercad/tree/main/.agents/skills/build123d) in the SliderCAD repository. Use that skill when writing or editing models. The rules below are specific to this repository.

1. **Canonical Layout:**
   - Models live at `models/<model_name>/<model_name>.py` with optional `presets.json` and `README.md`.
   - Reusable sub-components live at `components/<component_name>/<component_name>.py`.
   - Shared stdlib-only helpers live in `utils/` (`utils/params.py`, `utils/runner.py`).
2. **Use the Repository Helpers:**
   - Define parameters with `param(...)`, `param_list(...)` and `group(...)` from `utils/params.py`.
   - In `__main__`, preview and export through `run_model(...)` from `utils/runner.py`.
3. **Keep `utils/params.py` Stdlib-Only:**
   - `utils/params.py` is kept byte-identical to `slidercad/worker/params.py` and must have zero third-party dependencies.
4. **Standalone Component Reference Geometry:**
   - When a reusable component in `components/` renders mock host/reference geometry in standalone preview mode, keep the reference geometry as a **separate** `Part` in a returned `Compound` (never fused with the component itself).
   - Assign descriptive `.label` names to both children (e.g. `"Label Holder"` and `"Reference Bin Walls"`, or `"Pull Tab"` and `"Reference Rim"`), and style the reference part with translucent slate gray: `Color(0.55, 0.58, 0.64, 0.30)`.
   - Size the reference geometry large enough to exercise all placement/alignment parameters (e.g. a 3U-wide frame for Gridfinity components), and trim any internal boolean overlap from the component solid in standalone mode so it does not show through the translucent reference part.
   - Keep embedded mode (when host attachment arguments are provided) returning only the component `Part` / `Solid` without reference geometry.
