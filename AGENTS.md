# LOOP 2.0 Agent & Developer Guidelines

- **Primary Language:** Indian Sign Language (ISL) only — never substitute ASL datasets or labels.
- **No Fake Predictions:** Never return random or hardcoded predictions; if no model is loaded, report `MODEL_NOT_AVAILABLE`.
- **Privacy:** Never upload raw camera video to external AI services.
- **Verification:** Run `.\scripts\check.ps1` after changes to verify `pytest`, `tsc -b`, `vite build`, and `vitest`.
