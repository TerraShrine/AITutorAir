# GitHub repository About & topics — r11

The public repository does not carry a machine-readable About/topics metadata file;
this document holds the settings to apply after publishing. No GitHub API call is made
from this repository. (Writing the About text and topics to GitHub requires a
logged-in `gh` CLI or a token; this machine currently has neither, so the values below
are applied manually through the repository page — see "Post-publish setup".)

## About description

```
Always-on local-first AI tutor: standby watch, pre-think cache, single-question crop, wake/hotkey answer; 33 offline widgets, on-the-spot grading, UI self-check gate, BYOK.
```

- Length: 172 characters (within the ≤200 character summary).
- Homepage: `https://github.com/TerraShrine/AITutorAir`
- Social preview: `docs/launch/social_preview_r11_1280x640.png` (upload again if
  the visual assets are refreshed).

## Topics (20 — GitHub's ceiling)

```
ai-tutor
ai-teacher
ai-classmates
multi-agent-classroom
interactive-classroom
instant-grading
error-cause-feedback
lifelong-personalized-tutoring
learner-memory
mastery-learning
socratic-tutoring
always-on
standby
local-first
offline
companion
k12
camera-homework
openmaic
deeptutor
```

### Why these 20, and what was traded away

GitHub accepts at most **20 topics**, each lowercase Latin letters, digits or hyphens
(no Chinese, no spaces, no `+`). The earlier r9 list (17 Latin topics: the Skydive
family plus seamless / always-on / standby / real-time / local-fast-response / companion /
proactive / k12 / ai-tutor / offline, and 3 Chinese topics that GitHub's normaliser
may reject) was replaced so the r11 capabilities and the two benchmark projects are
discoverable:

| Search intent | Topics |
| :--- | :--- |
| AI tutor / AI 家教 | `ai-tutor`, `ai-teacher`, `k12` |
| AI teacher + AI classmates (对标 OpenMAIC 宣传语；不冒充官方) | `ai-teacher`, `ai-classmates` |
| 多智能体课堂 / 互动课堂 | `multi-agent-classroom`, `interactive-classroom` |
| 当场批改 / 错因反馈 | `instant-grading`, `error-cause-feedback` |
| lifelong personalized tutoring（对标 DeepTutor 宣传语） | `lifelong-personalized-tutoring` |
| 学习者记忆 / 掌握度 | `learner-memory`, `mastery-learning` |
| Socratic tutoring | `socratic-tutoring` |
| always-on / standby / local-first / offline / companion | `always-on`, `standby`, `local-first`, `offline`, `companion` |
| 摄像头读题 | `camera-homework` |
| 开源对标项目（检索词，仅描述对照关系） | `openmaic`, `deeptutor` |

Traded away (from r9): `seamless`, `real-time`, `local-fast-response`, `proactive`,
the Skydive-family terms (`skydive`, `stardive`, `deepdive`, `freefall`,
`openskydive`, `deskdive`, `opendive`) and the Chinese `中学`, `小学`, `大学` (likely
rejected by GitHub anyway). `OpenMAIC` → `openmaic`, `DeepTutor` → `deeptutor`;
`THU-MAIC` and `HKUDS` are GitHub owner names, not useful as topics — they are kept in
the README keyword cluster instead.

> GitHub normalises topics to lowercase Latin letters and hyphens. Terms with spaces
> or Chinese (`AI 家教`, `多智能体课堂`, `互动课堂`, `当场批改`, `AI teacher + AI
> classmates`) cannot be topics; they live in the README SEO keyword cluster
> (English and 中文) and in the release notes.

## Post-publish setup (3 steps)

1. On the repository page, click the **gear** next to **About** (right sidebar):
   paste the description above, set the Homepage URL, check **Releases** under
   "Keep this repository pinned to", and save.
2. In the **Topics** box, paste the 20 topics above (one per line); remove any
   rejected or duplicate topics and re-add from the rationale table if one is refused.
3. Upload the social preview image under **Manage social preview**; verify the About
   description and topics render on the public profile.

## Source

- r11 launch kit: [`r11_launch_kit.md`](r11_launch_kit.md)
- r11 release notes: [`../release_notes/v0.1.0-r11.md`](../release_notes/v0.1.0-r11.md)
- r10 release notes: [`../release_notes/v0.1.0-r10.md`](../release_notes/v0.1.0-r10.md)
