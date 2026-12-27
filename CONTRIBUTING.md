# Contributing to AITutorAir (ATA)

Thank you for your interest in contributing to AITutorAir! / 感谢你参与 AITutorAir 开源共建！

## 1. Branch & scope

- Open Pull Requests against `main`. Keep each PR focused on one clear issue or feature.
- Tutoring flow lives in `tutor/`; the reusable agent runtime lives in `src/skydive_agent/`.
- Note in your PR whether a change affects other platforms (macOS / Windows / Linux).

## 2. Zero secrets

Never commit:
- `.env.local`, API keys, tokens, passwords, cookies;
- private absolute paths, device IDs, or personal identity details;
- third-party textbook excerpts, personal handouts, voice samples, or session recordings.

Follow the release checklist in
[docs/发布流程与敏感信息扫描清单.md](docs/发布流程与敏感信息扫描清单.md).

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
