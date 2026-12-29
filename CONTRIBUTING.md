# Contributing to AITutorAir (ATA)

Thank you for your interest in contributing to AITutorAir! / 感谢你参与 AITutorAir 开源共建！

## 1. Branch & scope

- Open Pull Requests against `main`. Keep each PR focused on one clear issue or feature.
- Tutoring flow lives in `tutor/`; the reusable agent runtime lives in `src/skydive_agent/`.
- Note in your PR whether a change affects other platforms (macOS / Windows / Linux).

## 2. Repository scope

Keep commits focused on source code, documentation, and demo assets.

## 3. Local development

Requirements: Python `>= 3.11`.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e .

# Offline test suite — makes no external LLM API call
.venv/bin/pytest tutor/ -q
```

## 4. PR conventions

- Use conventional PR titles, e.g. `fix(tutor): ...`, `feat(widgets): ...`, `docs(readme): ...`.
- Link related issues on their own line, e.g. `Fixes #123`.
- Keep docs and README in sync with behavior changes.

## 5. Release process & mandatory self-check (发布流程与强制自查)

Every release (from `v0.1.0-r11` onwards) must ship a **release self-check report** written against the authoritative checklist: [`docs/qa/RELEASE_SELF_CHECK.md`](docs/qa/RELEASE_SELF_CHECK.md). The checklist defines the tick-box items (real packaged-App multi-size GUI geometry/pixel checks, right-hand single-question crop, session continuity, standby capture & pre-think cache, classroom loop & 33 widgets, external asset consistency, release & compliance), the report template, the blocking rules and the exemption rules.

**Hard rules (发布前必须):**

1. Write `docs/qa/reports/<tag>.md` from the template in the checklist and fill every item (A1–G11) with PASS/FAIL/N/A + evidence paths; archive the independent audit at `docs/qa/reports/<tag>_audit.md` (must be PASS).
2. Run the UI gate and external-screenshot rescan (`tools/r11_ui_gate.py --run` / `--scan`, or a successor parameterised by tag).
3. Run the unified self-check and keep its machine evidence:
   `.venv/bin/python tools/release_self_check.py --tag v0.1.0-r11 --run-gate --run-tests` → writes `docs/qa/reports/<tag>.evidence.json`; exit code must be 0 (`RESULT: PASS`).
4. Version consistency: App `Info.plist` (`tutor/build_board_app.sh`), `pyproject.toml`, `CITATION.cff`, `CHANGELOG.md`, `llms.txt`, README badges, `docs/release_notes/<tag>.md` and the git tag must agree.
5. Link the self-check report from `docs/release_notes/<tag>.md` (and keep README / `docs/launch/README.md` entries current).
6. Only then commit, create the annotated tag and push `main` + tag to `aitora` (never force-push).

**No report, failed gate, failed scan, failed tests or missing audit ⇒ no release.** Any automation failure blocks; a manual visual failure (clipping, wrong crop, cleared board, stale asset) also blocks and should get a new automated assertion. If a new user instruction conflicts with a checklist principle, follow the user, and record the exemption (rule, instruction, reason, mitigation) in the report's exemption table — never skip silently.

### 对外素材禁止携带的内容

- No old internal project/round code names in public docs or assets (enforced by the forbidden-token scan in `tools/release_self_check.py`).
- No real student homework, photos, names or private information; demo papers are self-written synthetic sheets. No local absolute user paths, keys or secrets.
- Public docs describe product features and technical facts only: no personal inner thoughts, sensitive content or “sanitisation rules”. Author line: Fudan University High School (affiliated) mathematics enthusiast. The project icon sits at the top of the README; do not mix in the personal avatar.
- All visual assets are produced deterministically (Pillow/OpenCV) from real app screenshots — no generative pixel image models. New versions use new file names (do not overwrite old assets); version bumps must not leave stale references.
- English copy uses formal written English; EN/ZH versions mirror each other.
