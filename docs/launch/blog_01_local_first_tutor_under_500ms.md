# Getting local first response under 500 ms on a four-core Intel Mac

*How AITutorAir makes the room react instantly — and why the cloud model is not in that number.*

Most AI tutoring tools feel slow for a simple reason: nothing happens until the network answers. You speak or show a page, the app uploads it, and for several seconds the interface sits still. For a pupil working at a desk, those seconds are where attention goes.

AITutorAir takes a different order. The local pipeline wakes on speech, requests a 4K frame and updates the stage display **before** the cloud model is called. On a four-core Intel i7 Mac (macOS 15.7.9) with a UGREEN FineCam 4K CM973, that local first response measured a median of **324.9 ms**.

## What “local first response” counts

| Stage | What happens | Median |
| :--- | --- | ---: |
| Speech energy-gate activation | 60 ms audio window plus per-block RMS/peak processing opens the capture window | 60.2 ms |
| 4K capture request | `capture.request` asks CameraBridge for a fresh 3840×2160 frame (issued at speech onset, overlapped with ASR) | 264.6 ms |
| Stage-status update | The five-stage pipeline widget advances on screen | 0.1 ms |
| **Total** | | **324.9 ms** |

The 4K capture request dominates — and that is the right thing to optimise. Five repeated runs were 223.1, 345.5, 182.4, 283.6 and 264.6 ms; the median is 264.6 ms. Because the request is written the moment speech is detected, this wait overlaps speech recognition instead of being added after it. Preview decoding (an 800×450 JPEG) takes another 18.0 ms but is not on the critical path for the first response, so it does not appear in the 324.9 ms total.

For comparison, a separate local stage — estimating and refining the skew of a synthetic 4K page — takes about 241 ms, and the full deskew plus question crop takes about 531 ms. Those happen after the first response and before the model’s text is rendered.

## Why the interface stays responsive

1. **A separate 4K stream and preview stream.** CameraBridge writes a full-resolution 3840×2160 JPEG at 0.5 fps when idle and a small 800×450 preview at 2 fps for the live pane; a capture request forces an immediate 4K frame. The UI never decodes 4K frames just to draw a thumbnail.
2. **Energy gate before VAD.** On silence, numpy RMS/peak checks skip Silero VAD entirely. In a 12-second 400×30 ms audio micro-benchmark, silent-audio CPU cost fell from 0.345 s (2.9% of one core) to 0.0238 s (0.20%) — about 15× cheaper.
3. **No waiting for partial transcripts in standby.** Outside an active session, partial ASR is disabled; the app waits for a complete utterance to detect the wake word. Inside a session, partials run at a 1.8 s interval only if enabled.
4. **A short, ordered final-ASR queue.** Up to two pending utterances are kept in order behind a slow decode, so a brief follow-up is not lost; if a third arrives, only the oldest pending item is dropped to keep the backlog bounded.
5. **Smaller working copies for vision maths.** Skew estimation and region expansion run on 480 px / 1400 px working copies and map results back to the 4K frame; OpenCV is capped at two threads so it does not starve the UI.

## What is *not* in the 500 ms

The cloud model’s first token. With a low-cost DeepSeek flash tier we observed roughly **2.5–6.4 s** for the first generated token in live sessions, depending on prompt length and network conditions. That is the reasoning step, and it is additional to the 324.9 ms local first response.

We think this split is the honest way to present it: the local first response is deterministic enough to benchmark and fast enough to feel immediate; the model latency depends on your provider and connection. Anyone promising a full model answer in under half a second is not measuring the same thing.

## Reproduce it

```bash
.venv/bin/python tools/bench_local_500ms.py
```

Raw figures and machine details live in [`local_500ms_benchmark.json`](local_500ms_benchmark.json). The round-8 before/after comparison is in [`perf_round8_before_after.json`](perf_round8_before_after.json).

*AITutorAir is Apache-2.0 open source: https://github.com/TerraShrine/AITutorAir*
