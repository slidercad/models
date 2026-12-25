# SliderCAD Models — Authoring & AI Context

This repository contains parametric [`build123d`](https://build123d.readthedocs.io/) 3D CAD models designed for [**SliderCAD**](https://github.com/slidercad/slidercad) and standalone Python execution.

> **Designing a part for a SliderCAD user? Do not put it here.** SliderCAD downloads this library
> as a read-only copy, and an update replaces it. Read its models as examples, and create the new
> model in the user's own library ("My Models", or whichever library they name). The rules below
> are for changing this library itself.

## Model Contract & Conventions

The general authoring rules (model contract, components, presets, modeling idioms, `build123d` reference) live in the [`slidercad-modeling` skill](https://github.com/slidercad/slidercad/tree/main/skills/slidercad-modeling) in the SliderCAD repository. Use that skill when writing or editing models. If it is not installed, read `SKILL.md` and `references/model_contract.md` (plus `references/components.md` for components) from that URL before writing code.

The rules below are specific to this repository.

1. **Canonical Layout:**
   - Models live at `<model_name>/<model_name>.py` at the repository root, with optional
     `presets.json` and `README.md` beside them. No folder name carries meaning to SliderCAD, so
     models sit where a reader looks first rather than behind a `models/` wrapper that contains
     everything and distinguishes nothing.
   - Reusable sub-components live at `components/<component_name>/<component_name>.py`, specs at
     `specs/<spec_name>/<spec_name>.py`, and shared Python helpers (`__role__ = "helper"`) at
     `helpers/<name>.py`. Each earns a root slot because its name appears in `import` statements,
     which makes it load-bearing in source rather than organisational.
   - These folder names are this library's convention, not SliderCAD's: it gives `components/`,
     `specs/`, `helpers/` and every other folder no meaning. Files import each other by plain name,
     and those imports keep resolving inside this library when another library imports a file as
     `slidercad_models.<path>`, so components may link specs directly.
   - `library.json` at the root declares `"id": "slidercad_models"` and `"source": "github.com/slidercad/models"` so other libraries can import its components via `slidercad_models.*`.
   - Moving a model renames it, since its ID is its path. Moving a file that something imports
     means updating the importers.
2. **Use the `slidercad` Package:**
   - Define parameters with `param(...)`, `param_list(...)`, `group(...)`, and `load_preset(...)` from `slidercad` (`pip install slidercad`; bundled automatically by the SliderCAD app).
   - When a model imports local `components.*`, call `register_libraries(__file__)` before those imports so standalone `python <model>/<model>.py` runs cleanly (it is a no-op inside SliderCAD's worker).
   - In `__main__`, use `main()` (or `run_model(...)` / `get_exports_dir(...)` for custom runners) from `slidercad`.
3. **Insert, Not Add:**
   - Use `insert(...)` to put geometry into a builder. `add(...)` is the same function under a
     deprecated name as of `build123d` 0.13, and emits a `DeprecationWarning`. `insert` has existed
     since 0.12, which is this library's floor.

## Validation

Before finishing any change to a model, component, spec or `presets.json`, run SliderCAD's
`check` command from the repository root, with a [SliderCAD](https://github.com/slidercad/slidercad)
checkout beside this one and a Python that has the CAD packages installed:

```bash
ruff format . && ruff check --fix .
PYTHONPATH=../slidercad python -m slidercad_cli check .
```

Ruff formats and lints the Python with the settings in `ruff.toml`, which match SliderCAD's own
(4-space indents, 120 columns). Install the version CI pins with `python -m pip install ruff==0.17.6`.
`check` runs the app's own pipeline: it builds every model and component at Base and every preset,
and fails if the geometry is degenerate, a preset sets a parameter that no longer exists, or a
`component_presets` key does not resolve. More than one solid is a warning, not a failure: some
components here build as several pieces on their own, such as the pair of rack rails. `--json`
gives machine-readable output, and
[`docs/CLI.md`](https://github.com/slidercad/slidercad/blob/main/docs/CLI.md) lists every check.
CI runs `ruff format --check .`, `ruff check .` and `check` against SliderCAD's `main` branch.

## Commits

- **No AI attribution**: add no AI attribution to commits or pull requests: no `Assisted-by:` or `Co-authored-by:` trailer naming an AI tool, and no generated-by footer in PR descriptions.
