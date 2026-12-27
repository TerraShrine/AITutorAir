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
