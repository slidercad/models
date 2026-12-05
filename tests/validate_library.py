#!/usr/bin/env python3
"""Validate that every model and component in this library actually builds.

Run from the repository root::

    python tests/validate_library.py

This is a behavioural check, not a schema check. It executes real geometry and
asserts the results are usable, because the only regression that matters in a
model library is "this no longer builds, or builds something degenerate".

What it checks, and why each one earns its place:

* **Every model and component builds at its defaults.** The baseline.
* **Every preset builds.** A preset is a shipped artifact: if it does not build,
  a user clicks it and gets an error.
* **The geometry is usable** - valid, non-zero volume, at least one solid. A
  failed boolean can return an empty compound, which a ``is not None`` check
  happily accepts.
* **Preset ``params`` resolve to real fields.** Renaming a dataclass field
  leaves stale presets behind that silently render something else.
* **``component_presets`` keys exist.** SliderCAD resolves an unknown component
  preset key to "no overrides" and renders component defaults without warning,
  so a typo here is invisible at runtime.
* **Every preset has a label.** It is what the UI puts in the preset list.

Deliberately not checked: the shape of ``presets.json`` beyond the keys used
above, and the names of models, parameters or entrypoints. Those are layout, not
behaviour, and `docs/MODEL_CONTRACT.md` in the SliderCAD repository is free to
widen them.
"""

from __future__ import annotations

import dataclasses
import importlib.util
import json
import sys
import traceback
import typing
from pathlib import Path
from types import ModuleType
from typing import Any

ROOT = Path(__file__).resolve().parent.parent

# Mirrors SliderCAD's own discovery: no directory name carries meaning, so a model is found
# wherever it sits. These are the only names skipped, and they are all tool output, test code
# or environments rather than anything hand-authored.
SKIP_DIRS = frozenset(
    {
        ".git", ".venv", "venv", "__pycache__", "node_modules",
        ".mypy_cache", ".pytest_cache", ".ruff_cache", "build", "dist",
    }
)
SKIP_ROOT_DIRS = frozenset({"exports", "tests", "test"})

# A component_presets value of "default" means "no component preset", matching
# SliderCAD's own resolution, so it is always valid.
NO_COMPONENT_PRESET = "default"


class ValidationError(Exception):
    """A model, component or preset failed to build or resolve."""


def load_module(script: Path) -> ModuleType:
    name = f"_slidercad_validate_{script.parent.name}"
    spec = importlib.util.spec_from_file_location(name, script)
    if spec is None or spec.loader is None:
        raise ValidationError(f"cannot load {script}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def find_entrypoint(module: ModuleType, stem: str) -> Any:
    """Return the CAD entrypoint, accepting any name the model contract allows."""
    candidates = [f"create_{stem}", "create", "build", "generate"]
    for name in candidates:
        fn = getattr(module, name, None)
        if callable(fn):
            return fn
    for name, value in vars(module).items():
        if name.startswith("create_") and callable(value) and getattr(value, "__module__", None) == module.__name__:
            return value
    raise ValidationError(f"no CAD entrypoint found (looked for {', '.join(candidates)})")


def find_params_class(module: ModuleType, stem: str) -> type:
    """Return the root ``*Params`` dataclass for this model."""
    expected = "".join(part.capitalize() for part in stem.split("_")) + "Params"
    cls = getattr(module, expected, None)
    if isinstance(cls, type) and dataclasses.is_dataclass(cls):
        return cls
    own = [
        value
        for name, value in vars(module).items()
        if name.endswith("Params")
        and isinstance(value, type)
        and dataclasses.is_dataclass(value)
        and getattr(value, "__module__", None) == module.__name__
    ]
    if len(own) == 1:
        return own[0]
    raise ValidationError(f"no root parameter dataclass found (expected {expected})")


def optional_group_class(instance: Any, key: str) -> type | None:
    """Return the dataclass an optional (``Group | None``) field holds once switched on."""
    hint = typing.get_type_hints(type(instance)).get(key)
    return next((arg for arg in typing.get_args(hint) if dataclasses.is_dataclass(arg)), None)


def apply_params(instance: Any, params: dict[str, Any] | None, path: str = "") -> Any:
    """Apply sparse preset overrides, failing loudly on fields that do not exist.

    A preset that sets values on an optional group that is off by default switches it on
    from that group's defaults, as SliderCAD does.
    """
    for key, value in (params or {}).items():
        here = f"{path}{key}"
        if not any(f.name == key for f in dataclasses.fields(instance)):
            raise ValidationError(
                f"preset sets {here!r}, which is not a field of {type(instance).__name__}"
            )
        current = getattr(instance, key)
        if current is None and isinstance(value, dict):
            group = optional_group_class(instance, key)
            if group is not None:
                current = group()
                setattr(instance, key, current)
        if isinstance(value, dict) and dataclasses.is_dataclass(current):
            apply_params(current, value, f"{here}.")
        else:
            setattr(instance, key, value)
    return instance


def assert_usable(result: Any, what: str) -> None:
    """Assert the build produced geometry someone could actually print."""
    if result is None:
        raise ValidationError(f"{what}: entrypoint returned None")
    volume = getattr(result, "volume", None)
    if volume is None:
        raise ValidationError(f"{what}: result {type(result).__name__} exposes no volume")
    if volume <= 0:
        raise ValidationError(f"{what}: volume is {volume}, so nothing was built")
    if getattr(result, "is_valid", True) is False:
        raise ValidationError(f"{what}: geometry is not valid")
    solids = result.solids() if hasattr(result, "solids") else []
    if len(solids) < 1:
        raise ValidationError(f"{what}: no solids in result")


def read_presets(directory: Path) -> dict[str, Any]:
    path = directory / "presets.json"
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except json.JSONDecodeError as exc:
        raise ValidationError(f"{path.relative_to(ROOT)} is not valid JSON: {exc}") from exc
    if not isinstance(data, dict):
        raise ValidationError(f"{path.relative_to(ROOT)} must hold a JSON object")
    presets = data.get("presets") or {}
    if not isinstance(presets, dict):
        raise ValidationError(f"{path.relative_to(ROOT)} 'presets' must be an object")
    return presets


def discover() -> list[Path]:
    """Return every canonical ``<dir>/<dir>.py`` script in the library, at any depth.

    Models live wherever the author put them -- at the root, under ``models/``, or grouped by
    domain -- so this walks the tree rather than trusting two folder names. It previously
    looked only in ``models/`` and ``components/``, which meant that moving the models to the
    root left it validating the components and reporting success.
    """
    scripts: list[Path] = []

    def walk(base: Path, depth: int) -> None:
        for entry in sorted(base.iterdir()):
            if not entry.is_dir():
                continue
            if entry.name.startswith(".") or entry.name in SKIP_DIRS:
                continue
            if depth == 0 and entry.name in SKIP_ROOT_DIRS:
                continue
            script = entry / f"{entry.name}.py"
            if script.is_file():
                scripts.append(script)
            walk(entry, depth + 1)

    walk(ROOT, 0)
    return scripts


def component_preset_keys() -> dict[str, set[str]]:
    """Map component directory name to the preset keys it actually defines."""
    keys: dict[str, set[str]] = {}
    for script in discover():
        directory = script.parent
        keys[directory.name] = set(read_presets(directory))
    return keys


def apply_component_presets(instance: Any, refs: dict[str, Any] | None) -> Any:
    """Enable each referenced group from its component preset, as SliderCAD does."""
    directories = {script.parent.name: script.parent for script in discover()}
    for group, wanted in (refs or {}).items():
        *parents, leaf = str(group).split(".")
        directory = directories.get(leaf)
        if directory is None:
            continue  # reported by check_component_references
        target = instance
        for name in parents:
            target = getattr(target, name)
        module = load_module(directory / f"{directory.name}.py")
        component = find_params_class(module, directory.name)()
        entry = read_presets(directory).get(str(wanted)) or {}
        setattr(target, leaf, apply_params(component, entry.get("params"), f"{group}."))
    return instance


def check_component_references(
    directory: Path, presets: dict[str, Any], available: dict[str, set[str]]
) -> list[str]:
    """Verify every component_presets reference points at a preset that exists."""
    failures: list[str] = []
    for preset_key, entry in presets.items():
        refs = (entry or {}).get("component_presets") or {}
        if not isinstance(refs, dict):
            failures.append(f"{directory.name}:{preset_key}: component_presets must be an object")
            continue
        for group, wanted in refs.items():
            component = str(group).split(".")[-1]
            if component not in available:
                failures.append(
                    f"{directory.name}:{preset_key}: component_presets references unknown "
                    f"component {component!r}"
                )
                continue
            if str(wanted) == NO_COMPONENT_PRESET:
                continue
            if str(wanted) not in available[component]:
                have = ", ".join(sorted(available[component])) or "none"
                failures.append(
                    f"{directory.name}:{preset_key}: component {component!r} has no preset "
                    f"{wanted!r} (defines: {have})"
                )
    return failures


def main() -> int:
    sys.path.insert(0, str(ROOT))
    scripts = discover()
    if not scripts:
        print(f"ERROR no models or components found under {ROOT}", file=sys.stderr)
        return 1

    available = component_preset_keys()
    failures: list[str] = []
    built = 0

    for script in scripts:
        directory = script.parent
        label = directory.relative_to(ROOT).as_posix()
        try:
            presets = read_presets(directory)
            module = load_module(script)
            entrypoint = find_entrypoint(module, directory.name)
            params_cls = find_params_class(module, directory.name)
        except ValidationError as exc:
            failures.append(f"{label}: {exc}")
            print(f"FAIL {label}: {exc}")
            continue
        except Exception as exc:  # import-time failure in the model itself
            failures.append(f"{label}: import failed: {type(exc).__name__}: {exc}")
            print(f"FAIL {label}: import failed: {type(exc).__name__}: {exc}")
            traceback.print_exc(limit=4)
            continue

        failures.extend(check_component_references(directory, presets, available))

        cases: list[tuple[str, dict[str, Any]]] = [("defaults", {})]
        for preset_key, entry in presets.items():
            if not isinstance(entry, dict):
                failures.append(f"{label}:{preset_key}: preset must be an object")
                continue
            if not str(entry.get("label") or "").strip():
                failures.append(f"{label}:{preset_key}: preset has no label for the UI")
            cases.append((preset_key, entry))

        for case, entry in cases:
            what = f"{label} [{case}]"
            try:
                instance = apply_component_presets(params_cls(), entry.get("component_presets"))
                result = entrypoint(apply_params(instance, entry.get("params")))
                assert_usable(result, what)
            except ValidationError as exc:
                failures.append(str(exc))
                print(f"FAIL {exc}")
                continue
            except Exception as exc:
                failures.append(f"{what}: {type(exc).__name__}: {exc}")
                print(f"FAIL {what}: {type(exc).__name__}: {exc}")
                traceback.print_exc(limit=4)
                continue
            built += 1
            print(f"ok   {what}")

    print()
    if failures:
        print(f"{len(failures)} failure(s):")
        for failure in failures:
            print(f"  - {failure}")
        return 1
    print(f"all good: {built} build(s) across {len(scripts)} models and components")
    return 0


if __name__ == "__main__":
    sys.exit(main())
