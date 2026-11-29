# SliderCAD Models — Authoring & AI Context

This repository contains parametric [`build123d`](https://build123d.readthedocs.io/) 3D CAD models designed for [**SliderCAD**](https://github.com/slidercad/slidercad) and standalone Python execution.

## Model Contract & Conventions

1. **Canonical Layout:**
   - Models live at `models/<model_name>/<model_name>.py` with optional `presets.json` and `README.md`.
   - Reusable sub-components live at `components/<component_name>/<component_name>.py`.
   - Shared stdlib-only helpers live in `utils/` (`utils/params.py`, `utils/runner.py`).
2. **Parametric `@dataclass` as Single Source of Truth:**
   - Define all parameters in `<Model>Params` using `param(...)`, `param_list(...)`, and nested `group(...)` from `utils/params.py`.
   - Use `Literal[...]` for dropdown choices, `Optional[T] = param(None, ...)` for auto-computed values, and `enabled: bool` inside optional feature groups.
   - Use `when={"<field_or_path>": <value_or_list>}` for conditional parameters.
   - Decorate `<Model>Params` with `@default_preset("<Label>", desc="...")` when defaults represent a specific real-world object.
3. **Side-Effect-Free Imports & Generator Function:**
   - Expose `create_<model>(params: <Model>Params) -> Part | Compound | Solid` with zero side effects (no file writes or viewer calls).
   - Expose `export_filename(params: <Model>Params) -> str` returning a lowercase `snake_case` stem without extension.
   - Never import `ocp_viewer` / `ocp_vscode` or construct geometry at module top-level; keep `run_model(...)` strictly inside `if __name__ == "__main__":`.
   - Define top-level `EXPORT_STL: bool = False` and `EXPORT_STEP: bool = False` (always `False` by default).
4. **Presets (`presets.json` v1):**
   - Use the SliderCAD `schema_version: 1` envelope (`{ "schema_version": 1, "default": { ... }, "presets": { ... } }`).
   - Never commit generated `.stl`, `.step`, `.stp`, or `.3mf` files.
5. **Keep `utils/params.py` Stdlib-Only:**
   - `utils/params.py` is kept byte-identical to `slidercad/worker/params.py` and must have zero third-party dependencies.
6. **Standalone Component Reference Geometry:**
   - When a reusable component in `components/` renders mock host/reference geometry in standalone preview mode, keep the reference geometry as a **separate** `Part` in a returned `Compound` (never fused with the component itself).
   - Assign descriptive `.label` names to both children (e.g. `"Label Holder"` and `"Reference Bin Walls"`, or `"Pull Tab"` and `"Reference Rim"`), and style the reference part with translucent slate gray: `Color(0.55, 0.58, 0.64, 0.30)`.
   - Size the reference geometry large enough to exercise all placement/alignment parameters (e.g. a 3U-wide frame for Gridfinity components), and trim any internal boolean overlap from the component solid in standalone mode so it does not show through the translucent reference part.
   - Keep embedded mode (when host attachment arguments are provided) returning only the component `Part` / `Solid` without reference geometry.
