# `rpi-bad-power-ng-marketplace` — Agent & Engineering Guide (`AGENTS.md`)

## 1. Repository Overview

- **Integration:** `rpi_power_ng` (*Raspberry Pi Power Supply Checker NG*), published in the official **Home Assistant Marketplace (2026.11+) / HACS default catalog** (`hacs/default` [PR #15486](https://github.com/hacs/default/pull/15486), merged `2026-12-17`).
- **Underlying Library:** [`marcomsousa/rpi-bad-power-ng`](https://github.com/marcomsousa/rpi-bad-power-ng) (imported strictly via the non-colliding `rpi_bad_power_ng` namespace to avoid shadowing Home Assistant Core's built-in `rpi_power`).
- **Minimum Home Assistant Version:** `2026.3.0` (supports local `brand/` icons; omit `config_entry_id=` on `ir.async_create_issue` for 2026.3–2026.10 compatibility).

## 2. Key Architecture & Invariants

- **`manifest.json` key order:** `"domain"`, `"name"`, then all remaining keys strictly alphabetical (enforced by Hassfest and `tests/test_metadata.py`). Keep `"version"` in sync with `pyproject.toml` and `"requirements"` pinned to the published PyPI `rpi-bad-power-ng` release.
- **`hacs.json`:** Uses `zip_release: true`, `filename: "rpi_power_ng.zip"`, `homeassistant: "2026.3.0"`. Do not add deprecated `render_readme`.
- **Translations:** Resolved strings (zero `[%key:...]` refs) with identical leaf key sets and `{placeholder}` tokens across `strings.json` and `translations/{de,en,es,fr,pt}.json`.
- **Platforms:** `binary_sensor.py` (`PARALLEL_UPDATES = 0`) and `sensor.py` (`PARALLEL_UPDATES = 0`).
- **Diagnostics:** Recursively convert tuples to lists (`_json_safe`) before calling `async_redact_data` (`serial_number` redacted).
- **Brand assets:** Exact `256x256` (`brand/icon.png`) and `512x512` (`brand/icon@2x.png`) PNGs; zero `[WARNING] [BRAND_IMAGES]` in Hassfest.

## 3. Verification Commands (Always use `uv`)

```bash
uv sync --all-groups
uv run ruff check --no-fix .
uv run ruff format --check .
uv run mypy custom_components tests
uv run pytest
```

## 4. Release Ordering

1. Verify `Validate` (`HACS Validation` + `Hassfest Validation`, zero `ignore` keys) and `CI` pass green on `main` **before** publishing a GitHub Release.
2. Publish a full GitHub Release matching `manifest.json` `"version"` (`release.yml` builds and uploads `rpi_power_ng.zip`).
3. Upgrade & restart Marco's live Raspberry Pi 5 Home Assistant via `home-assistant` MCP and verify diagnostics, entities, reload, and logs.
