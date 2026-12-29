# Seven-day launch plan

Aim: put AITutorAir in front of people who genuinely benefit (pupils, parents, teachers, local-first developers), earn the first 20–50 stars and a handful of useful issues — not vanity spikes. Keep every claim reproducible from the repo.

## Before Day 1 (done / 30 min)

- [x] Repository description, homepage (Release link) and 20 topics set on GitHub.
- [x] TerraShrine author avatar (land temple) and AITutorAir project icon (AI tutor emblem) in place.
- [x] README: British-English hero, Fudan Affiliated High School author note, 324.9 ms local-response table.
- [x] r12 release published with stable single-question crop, preserved board across turns, pre-think warm path, immersive layout and nine-size UI gate.
- [x] Performance round 8 committed: lighter camera preview/idle ASR, 480/1400 px deskew working copies.
- [x] Issue templates and CI workflow.
- [x] Press kit, bilingual press release, FAQ, Chinese technical blogs, share links, outreach playbook and three social cards prepared.
- [ ] Upload `docs/launch/social_preview_r12_1280x640.png` in GitHub repo Settings → Social preview.
- [ ] Pin the r12 Release; create six “good first issue” issues from `good_first_issues.md`.
- [ ] Enable GitHub Discussions (Settings → Features) if you want Q&A in one place.

## Day 1 — Show HN + GitHub topics

- Post Show HN (08:00–10:00 US Eastern, Tuesday/Wednesday; see `launch_kit_en.md`). Title: “Show HN: AITutorAir – a local-first AI tutor that reads your workbook at 4K”.
- Reply to every technical comment within 24 h, especially benchmark questions: be explicit that 324.9 ms is the **local first response**, while the cloud model first token is extra (2.5–6.4 s observed).
- Share the 1280×640 social preview and ~44 s demo clip in the first comment.
- Metric to watch: referrers to the r12 Release and number of substantive questions.

## Day 2 — Chinese technical communities

- Publish the 知乎 article (adapted from `blog_01_local_first_tutor_under_500ms.md`, in Chinese if time allows).
- Post a short 即刻/微博 update with the 324.9 ms table and a link to the release.
- Reply to comments with links to the benchmark JSON and `tools/bench_local_500ms.py` so people can reproduce.

## Day 3 — Product Hunt

- Schedule the launch for 00:01 US Pacific; upload logo (AITutorAir project icon), gallery, and 1280×640 social preview.
- Use the Product Hunt draft from `launch_kit_en.md`; pin the maker comment.
- Ask two or three people who actually tried it to leave honest feedback — not coordinated upvotes.

## Day 4 — Reddit (local-first + education)

- r/LocalLLaMA or r/selfhosted: lead with local ASR, BYOK, local image pipeline, no sign-up.
- r/edtech: lead with the Socratic whiteboard, any-angle deskew, and the parent/pupil use case.
- Read each subreddit’s self-promotion rules first; one post per community, no cross-post spam.

## Day 5 — Demo video + B 站/小红书

- Publish `docs/launch/demo_aitutorair_r12.mp4` / `.gif` (~44-second walkthrough of real screens achieved).
- B 站: technical walkthrough (4K capture → model angle → local deskew → whiteboard → hint).
- 小红书: parent-facing story “只给提示不给答案的 4K AI 家教”, with two screenshots and the 324.9 ms figure.

## Day 6 — Awesome-list PRs and teacher outreach

- Open one PR to the most relevant awesome list (education or local AI), formatted to their rules; use the PR template in `awesome_lists_and_pr_targets.md`.
- Send short personal notes to 3–5 maths/physics teachers or ed-tech bloggers who cover AI in education; offer a demo, not a favour.
- Convert the two technical write-ups (`blog_01`, `blog_02`) into Dev.to / Medium / 知乎 posts with canonical links back to the repo.

## Day 7 — Review, reply, ship a fix

- Triage every issue: label `bug`, `good first issue`, `enhancement`, `question`.
- Ship one visible fix or improvement from user feedback (even a README clarification), tag `v0.1.0-r12` only if warranted.
- Post a short “week one” note: what people asked for, what changed, what is next. Thank contributors by name.

## Metrics to track (honest, weekly)

| Metric | Where | Day 7 target |
| :--- | :--- | :--- |
| Stars | GitHub repo | 20–50 |
| Forks | GitHub repo | 3–8 |
| r12 Release downloads | Release page / API | 30+ |
| Non-author issues/discussions | GitHub | 3–8 |
| Referrers from HN / Reddit / 知乎 / B 站 | GitHub Insights → Traffic | 3+ active sources |
| Bench reproduction reports | Issues | 1+ independent run |

## Guardrails

- Never buy stars, use vote rings, or post the same text across communities.
- Never claim the whole answer is generated in 324.9 ms; say “local first response” and show the breakdown.
- Ask for feedback and issues before asking for stars; stars follow usefulness.