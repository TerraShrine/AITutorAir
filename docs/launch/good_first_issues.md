# Good first issues (ready to create on GitHub)

Create these as individual issues with labels `good first issue`, `help wanted`, `documentation` or `enhancement`. Each is deliberately scoped for a new contributor; replace check-box placeholders only if you want to add a hint.

---

## 1. Add a Windows smoke-test script for `tutor/app.py`

**Labels:** `good first issue`, `help wanted`, `platform: windows`

**Body:**
AITutorAir is tested mainly on macOS (Intel). We have a Windows UI folder but no repeatable smoke-test script.

Task:
- Add `scripts/smoke_windows.ps1` that creates a venv, installs `-e .`, runs `pytest tests -q`, and prints Python/PySide6 versions.
- Document it in a short “Windows (experimental)” subsection of `README.md`.
- Do not change runtime behaviour; this is a test harness only.

Acceptance: script runs to completion on Windows 11 and the README explains expected output.

---

## 2. Benchmark harness for local first response on your own machine

**Labels:** `good first issue`, `help wanted`, `benchmark`

**Body:**
`tools/bench_local_500ms.py` reproduces our 324.9 ms median on a four-core Intel i7 Mac. We need independent runs from other machines to know how this varies.

Task:
- Run the script on your hardware.
- Add a short results table to `docs/launch/community_benchmarks.md` (create it) with CPU, OS, camera, gate/capture/UI medians and total.
- If your platform lacks `capture.request`, report `N/A` and explain.

Acceptance: one row per contributor, raw JSON linked or pasted in a gist, no invented numbers.

---

## 3. Add OCR-friendly unit tests for `parse_model_angle`

**Labels:** `good first issue`, `tests`, `good`

**Body:**
`parse_model_angle` accepts `【角度】θ` and legacy `【方向】0|90|180|270`. Edge cases are under-tested.

Task:
- Add tests for: decimal angles, negative angles, ±180°, whitespace/newlines inside the marker, missing marker, malformed number, multiple markers (first wins).
- Do not change production code unless a test reveals a real bug; if so, explain it in the PR.

Acceptance: tests pass with `.venv/bin/pytest tutor/test_socratic*.py -q`.

---

## 4. Add a “first run” troubleshooting section to README

**Labels:** `good first issue`, `documentation`

**Body:**
New users most often hit camera permission, missing microphone selection, or an empty `.env.local`.

Task:
- Expand `README.md` with a concise “If the first run fails” section covering: camera not found, wrong microphone selected, missing API key, and how to run the offline tests.
- Keep British-English style and no more than 15 lines.
- Check every command works from a clean clone.

Acceptance: a new user can follow it without reading source code.

---

## 5. Record a 20-second demo clip using the synthetic paper

**Labels:** `good first issue`, `help wanted`, `documentation`

**Body:**
We need a short, honest demo clip for the README and social preview.

Task:
- Use the self-written synthetic paper in `docs/screenshots/demo_question_paper_20261227.png` (do not use real coursework).
- Show: paper under camera → deskewed question in the right card → whiteboard with a Socratic hint.
- Keep it ≤ 25 s, 1280×720 or 1920×1080, subtitles in English.
- Add the file under `docs/launch/` and link it from the README screenshot section.

Acceptance: file plays in a browser, no personal notifications or identifying details visible.

---

## 6. Add a `--version` flag and print it in the log header

**Labels:** `good first issue`, `enhancement`

**Body:**
When users report a bug, the first question is “which version?”.

Task:
- Add `--version` to `tutor/app.py` (and `tutor/board.py` if applicable), reading the version from `pyproject.toml` or a single source of truth.
- Log the version once at startup in `tutor.log`.
- Add one test that `--version` exits 0 and prints `AITutorAir`.

Acceptance: `python tutor/app.py --version` prints the version; tests pass.