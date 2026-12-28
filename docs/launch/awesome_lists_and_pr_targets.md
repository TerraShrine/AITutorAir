# Awesome lists, directories and PR targets

Use this as a working list. **Check each project's current contribution guidelines before opening a PR**; many lists require a specific format, alphabetical order, a minimum age/stars threshold, or an issue first. Never mass-submit identical text. One thoughtful submission per community is worth more than twenty generic ones.

## Tier 1 — high-intent, education / local AI

| Target | Why it fits | Suggested entry | Notes |
| :--- | :--- | :--- | :--- |
| `awesome-education` lists on GitHub | Teachers and parents search here | “AITutorAir — Local-first Socratic AI tutor with 4K workbook reading and any-angle deskew.” | Search GitHub for the currently maintained education awesome list; check the PR template. |
| `awesome-local-ai` / `awesome-local-first` lists | Local-first, BYOK, on-device ASR, no subscription | “AITutorAir — macOS AI tutor that keeps capture, ASR and session memory local; brings its own OpenAI-compatible key.” | Emphasise on-device processing and BYOK. |
| `awesome-ai-tutors` / `awesome-tutoring` | Direct category match | “AITutorAir — open-source Socratic tutor with interactive whiteboard and 4K camera capture.” | Check whether lists require a working demo link. |
| `awesome-openai-compatible` | Works with DeepSeek or any OpenAI-compatible `/v1/chat/completions` endpoint | “AITutorAir — local-first tutor client for OpenAI-compatible endpoints.” | Link the config section of the README. |
| `awesome-macos` / `awesome-mac` | Native-ish macOS desktop app (PySide6) with Intel build | “AITutorAir — Open-source AI tutor for macOS with 4K camera capture and whiteboard.” | Mention Python/PySide6 stack if the list tracks native frameworks. |

## Tier 2 — technical / computer-vision

| Target | Why it fits | Suggested entry |
| :--- | :--- | :--- |
| `awesome-ocr` / `awesome-document-processing` | Any-angle deskew + question crop pipeline | “AITutorAir — VLM-returned rotation angle fused with local projection deskew for 4K worksheets.” |
| `awesome-computer-vision` | Local projection + Hough refinement, 4K working copy | Link the blog post “Why the model returns a rotation angle” rather than the repo root. |
| `awesome-ai-agents` | AI agent workspace with tools/widgets | Describe it as a local-first tutoring agent with tools, not as a generic chatbot. |
| `awesome-selfhosted` | Local session data and local models path | Check their strict criteria: must be self-hostable and have a license file. |

## Tier 3 — places that are not awesome lists

- **GitHub topic pages:** `#ai-tutor`, `#socratic-tutoring`, `#document-deskew`, `#local-first`, `#edtech`, `#openai-compatible` — already set in repository topics.
- **Hugging Face Spaces / community posts:** show the r10 screenshot and benchmark; link to release.
- **Hacker News Show HN:** use `launch_kit_en.md`; best posted mid-week morning US Eastern time; reply to every technical question.
- **Reddit:** r/edtech, r/selfhosted, r/LocalLLaMA, r/macapps — read each subreddit’s self-promotion rules first; use the tailored draft in `launch_kit_en.md`.
- **Product Hunt:** schedule for a Tuesday/Wednesday; use the 1280×640 social preview and the Product Hunt draft.
- **Chinese communities:** 知乎、小红书、B 站、即刻；use `launch_kit_zh.md` and include the 324.9 ms benchmark table.

## PR description template

```markdown
### What does this add?

AITutorAir — an open-source, local-first AI tutor for macOS. A 4K camera reads a
workbook at any angle, the vision model returns the question region plus its
rotation angle, and a local projection estimator fuses the angle and crops the
full question into a right-hand card. A Socratic whiteboard then guides the
pupil with staged hints. Local wake-gate, capture request and status update
measured 324.9 ms median on a four-core Intel i7 Mac.

- Repo: https://github.com/TerraShrine/AITutorAir
- Release: https://github.com/TerraShrine/AITutorAir/releases/tag/v0.1.0-r10
- License: Apache-2.0
- Platform: macOS (Intel tested); Python 3.11+/PySide6
- Author: independent project founded by a mathematics enthusiast at Fudan
  University High School (Fudan Affiliated High School), Shanghai
```

## Awesome-list entry (one line, adapt format to the target)

```markdown
- [AITutorAir](https://github.com/TerraShrine/AITutorAir) - Open-source, local-first AI tutor for macOS: 4K camera captures a workbook at any angle, straightens and crops each question, then offers Socratic guidance on an interactive whiteboard. Local first response under 500 ms; BYOK with DeepSeek/OpenAI-compatible models. `Apache-2.0` `Python`
```

## Outreach order (highest signal first)

1. Show HN (English, technical audience) — Tuesday or Wednesday, 8–10 a.m. US Eastern.
2. Product Hunt — same week, with the 1280×640 visual and GIF.
3. r/LocalLLaMA and r/selfhosted — lead with local-first/BYOK details.
4. r/edtech and parent/teacher communities — lead with the Socratic and deskew demos.
5. Awesome-list PRs — one at a time, following each list’s format.
6. Chinese platforms — 知乎专栏（technical story）, B 站（demo video）, 小红书（parent-facing story）.

## What to say when asking for a star/fork

Do not lead with “please star my repo”. Lead with the specific problem solved and the evidence:

> If you know a pupil or parent who revises from printed worksheets, AITutorAir might be useful: it reads the page at 4K, fixes the angle, and gives Socratic hints instead of the answer. It is Apache-2.0 and runs locally with your own key. If the deskew or the 324.9 ms local benchmark is interesting, a star helps others find it; issues on what breaks for real worksheets are even more valuable.