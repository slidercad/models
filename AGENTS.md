# SliderCAD Models — Authoring & AI Context

This repository contains parametric [`build123d`](https://build123d.readthedocs.io/) 3D CAD models designed for [**SliderCAD**](https://github.com/slidercad/slidercad) and standalone Python execution.

## Model Contract & Conventions

The general authoring rules (model contract, components, presets, modeling idioms, `build123d` reference) live in the [`slidercad-modeling` skill](https://github.com/slidercad/slidercad/tree/main/.agents/skills/slidercad-modeling) in the SliderCAD repository. Use that skill when writing or editing models. If it is not installed, read `SKILL.md` and `references/model_contract.md` (plus `references/components.md` for components) from that URL before writing code.

The rules below are specific to this repository.

1. **Canonical Layout:**
   - Models live at `models/<model_name>/<model_name>.py` with optional `presets.json` and `README.md`.
   - Reusable sub-components live at `components/<component_name>/<component_name>.py`.
   - Shared stdlib-only helpers live in `utils/` (`utils/params.py`, `utils/runner.py`).
2. **Use the Repository Helpers:**
   - Define parameters with `param(...)`, `param_list(...)` and `group(...)` from `utils/params.py`.
   - In `__main__`, preview and export through `run_model(...)` from `utils/runner.py`.
3. **Keep `utils/params.py` Stdlib-Only:**
   - `utils/params.py` is kept byte-identical to `slidercad/worker/params.py` and must have zero third-party dependencies.

## Validation

Before finishing any change to a model, component or `presets.json`, run the library validator from
the repository root:

```bash
python tests/validate_library.py
```

It builds every model, every component and every preset, and fails if the geometry is degenerate, a
preset sets a parameter that no longer exists, or a `component_presets` key does not resolve. CI runs
exactly this command and nothing else.
