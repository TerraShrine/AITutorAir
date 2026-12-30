# Third-Party Notices — AITutorAir (ATA)

This product bundles or adapts third-party open-source components and assets.
Each component remains under its own license. This notice lists every
third-party work used in the public repository, its license, and the required
attribution. Full license texts are shipped next to the original component or
in this document where the component is a small dependency.

- Project: **AITutorAir (ATA)** — open-source local AI study companion
- Main project license: **Apache-2.0** (see [LICENSE](LICENSE)), **except** the bundled LiveBook component under `tutor/livebook/`, which is licensed **CC BY-NC-SA 4.0** (non-commercial, share-alike) — see §7.
- Last reviewed: 2026-12-30

> If a component is listed as "not redistributed", it is referenced for
> local-only builds or inspiration and its source/data is excluded from this
> public repository.

---

## 1. Adapted upstream baseline

| Component | Purpose | Source | License | Redistribution / attribution |
| :--- | :--- | :--- | :--- | :--- |
| MiniSkydive (MiG-NJU) agent baseline | Real-time voice/vision agent runtime reused as the local agent foundation (`src/skydive_agent/`, `app/`, `linux/`, `windows/`, `android/`, `plugin/`) | https://github.com/MiG-NJU/MiniSkydive | Apache-2.0 | Allowed. Original copyright and Apache-2.0 notice retained; adapted files are marked where practical. No upstream code is copied under a different license. |

## 2. Bundled JavaScript / web assets

| Component | Version | Purpose | Source | License | Notes |
| :--- | :--- | :--- | :--- | :--- | :--- |
| KaTeX | 0.19.2 | Rendering math formulas in the tutor board (`tutor/assets/katex/`) | https://github.com/KaTeX/KaTeX | MIT | Allowed. Copyright notice retained in bundled package; KaTeX fonts are part of the KaTeX MIT distribution. |
| three.js | r-series | 3D scene in the upstream arena benchmark (`skydive-arena/robot/`) | https://threejs.org | MIT | Allowed. License text: `skydive-arena/robot/THREE-LICENSE.txt`. |
| MuJoCo bundle | 3.x | Physics simulation in the upstream arena benchmark | https://github.com/google-deepmind/mujoco | Apache-2.0 | Allowed. License text: `skydive-arena/robot/MUJOCO-LICENSE.txt`. |
| Noto Sans | — | Arena benchmark typography | https://fonts.google.com/noto | SIL OFL 1.1 | Allowed. License text: `skydive-arena/NOTO-LICENSE.txt`. |
| franc | 5.x | Language detection in arena desk | https://github.com/wooorm/franc | MIT | Allowed. License: `skydive-arena/desk/franc-license.txt`. |
| @flatten-js/interval-tree | 1.1.3 | Geometry interval index in arena desk | https://github.com/alexbol99/flatten-interval-tree | MIT | Allowed; full text in `skydive-arena/desk/notices.txt`. |
| @floating-ui/core | 1.8.0 | Floating UI positioning in arena desk | https://floating-ui.com | MIT | Allowed; full text in `skydive-arena/desk/notices.txt`. |

The arena desk `package-lock.json` records the exact upstream npm dependency
versions; `skydive-arena/desk/notices.txt` carries the corresponding MIT texts.

## 3. Python runtime dependencies

Installed into the local virtualenv (declared in `pyproject.toml`); the wheels
are **not** redistributed in this repository. Listed here so downstream
packagers can track their obligations.

| Package | License expression |
| :--- | :--- |
| httpx | BSD-3-Clause |
| NumPy | BSD-3-Clause (also 0BSD, MIT, Zlib, CC0-1.0 for parts) |
| onnxruntime | MIT |
| Pillow | MIT-CMU (HPND) |
| pydantic | MIT |
| python-multipart | Apache-2.0 |
| sherpa-onnx | Apache-2.0 |
| sounddevice | MIT |
| Starlette | BSD-3-Clause |
| Uvicorn | BSD-3-Clause |
| websockets | BSD-3-Clause |
| pyobjc (Quartz / ApplicationServices) | MIT |
| OpenCV (opencv-python-headless) | Apache-2.0 |
| **PySide6** | **LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0-only** (wheel ships LGPL-3.0) |

### PySide6 / Qt LGPL obligation note

PySide6 is the official Qt for Python binding and is licensed under the
**LGPL-3.0** (among alternatives). In this project PySide6 is imported and
called dynamically as a shared library; it is **not** statically linked into
our own source. Under LGPL-3.0:

- You may redistribute this project with PySide6 used over the LGPL boundary;
- the project source must remain available and users must be able to replace
  the LGPL library version (our code does not modify PySide6 itself);
- do not wrap PySide6 calls in a statically linked proprietary binary without
  reviewing Qt's commercial licensing options.

If you ship a closed-source commercial build, evaluate whether you need a Qt
commercial license; see https://www.qt.io/licensing/.

## 4. On-device speech models

| Component | Purpose | License | Redistribution / attribution |
| :--- | :--- | :--- | :--- |
| SenseVoiceSmall weights | Local ASR (on-device streaming speech recognition via sherpa-onnx) | **FunASR Model Open Source License Agreement v1.1** (commercial use allowed with source/credit and retention of the SenseVoiceSmall name) | Weights are **not** bundled in this public repo; download separately for offline use. Attribution required per the model card: https://github.com/FunAudioLLM/SenseVoice |
| SenseVoice source code | ASR model implementation reference | MIT | Not redistributed; referenced only. |
| Silero VAD model | On-device voice activity detection | MIT | Model file downloaded locally for offline use; not bundled in the repo. |

## 5. Cloud model / API services

- This project calls an OpenAI-compatible cloud LLM endpoint (default
  DeepSeek-compatible). No model weights, training data, or service code from
  DeepSeek are bundled or redistributed. Usage of the cloud API is governed by
  the provider's own platform terms of service; the user supplies their own
  API key.

## 6. Not redistributed (local-only / inspiration only)

| Item | Reason |
| :--- | :--- |
| Local textbook knowledge base (`knowledge/chunks.jsonl`, `catalog.json`, `sources/`, `.index_cache.pkl`) | Contains extracted excerpts from third-party textbooks (人教版 / 沪教版 / 沪科技版 etc.) whose copyright belongs to the respective publishers. Excluded from the public repo; the local KB is built only on the maintainer's own machine. |
| Personal handouts and wrong-question lectures | Private study material; not redistributed. |
| `skills/` methodology derived from DeepTutor / livebook / open-source teaching collections | Markdown notes compiled locally as inspiration; no upstream skill code is copied verbatim. |
| User voice samples, session recordings, screenshots of personal work | Personal data; excluded from the public repo. |

## 7. Bundled LiveBook interactive textbooks (`tutor/livebook/`)

| Component | Purpose | Source | License | Redistribution / attribution |
| :--- | :--- | :--- | :--- | :--- |
| LiveBook (活页课本) runtime, 240 lessons, kit components and source snapshot (`tutor/livebook/`) | 33 textbooks / 240 interactive 3D & 2D lab pages, plus base apparatus/step/prediction/data/chart components embedded in AITutorAir via the `livebook` widget and “活页实验室” panel | https://github.com/derekfuture/livebook (snapshot commit `ecb0b0a3e5ff5706fd8497951527406bb9ea8e46`, 2026-12-26) | **CC BY-NC-SA 4.0** (Attribution–NonCommercial–ShareAlike 4.0 International) | **Permitted for non-commercial use only.** Keep attribution to `derekfuture`, upstream link and licence link; any adaptation of the LiveBook code/lessons must stay under CC BY-NC-SA 4.0 and state changes. Full notice: [`tutor/livebook/NOTICE.md`](tutor/livebook/NOTICE.md), licence text: [`tutor/livebook/LICENSE`](tutor/livebook/LICENSE). Textbook PDFs are not bundled. The rest of AITutorAir remains Apache-2.0, but any distribution that includes this directory must comply with the non-commercial ShareAlike terms and must not be presented as Apache-2.0-only. |

---

## MIT License text (reference)

> Permission is hereby granted, free of charge, to any person obtaining a
> copy of this software and associated documentation files (the "Software"),
> to deal in the Software without restriction, including without limitation
> the rights to use, copy, modify, merge, publish, distribute, sublicense,
> and/or sell copies of the Software, and to permit persons to whom the
> Software is furnished to do so, subject to the following conditions:
>
> The above copyright notice and this permission notice shall be included in
> all copies or substantial portions of the Software.
>
> THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
> IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
> FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
> AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
> LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING
> FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER
> DEALINGS IN THE SOFTWARE.

## Apache-2.0 summary

Licensed under the Apache License, Version 2.0 (the "License"); you may not
use these files except in compliance with the License. A copy of the License
is in [LICENSE](LICENSE).
