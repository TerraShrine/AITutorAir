# Why the model returns a rotation angle: 4K deskew that survives any tilt

*`【角度】θ` from the vision model, fused with a local projection estimator, then a complete question block cropped upright.*

A worksheet photographed by a webcam or phone is rarely square to the frame. It might be tilted 7°, 15°, or upside down. Older capture pipelines handle this with four options — 0°, 90°, 180°, 270° — which is useless for the ordinary case of a page lying at a slight angle.

AITutorAir makes the vision model part of the measurement. Alongside the question text and region, the model is asked to return a continuous rotation angle:

```text
【角度】θ
```

θ is a float in [−180, 180], clockwise positive, and may include a decimal. The legacy `【方向】0|90|180|270` line is still accepted as a fallback. `socratic.parse_model_angle()` normalises whatever the model returns.

That angle is a good starting point, not the final word. Language models are strong at identifying the semantic block (“this is question 18, including its diagram”) but can be off by a degree or two on pure geometry. So the local pipeline treats the model angle as a prior and refines it with classical computer vision:

1. **Weighted fusion for small angles.** `vision_region.estimate_skew_angle()` rotates a downscaled working copy (long side 480 px) over a coarse angular grid (2° step), scores horizontal projection sharpness of the text mask, then refines at 0.1°. When the model angle and the local peak agree closely, the two are fused by confidence.
2. **Rotate first, then estimate the residual for large angles or turns.** An earlier fusion rule trusted the local projection whenever the two estimates differed by 25° or more, so 90°/180°/270° pages were left at 0° and stayed sideways or upside down; rounding anything above 45° to 90° also lost arbitrary tilts. The current `estimate_skew_with_model()` first rotates the downscaled image by the model angle, then estimates the residual tilt locally and adds the two, covering the full 0–360° range. Across 45 simulated pages with ±3° noise on the model angle, the error stayed within 0.8°; synthetic 4K pages at 0–135°, 180° and 270° stayed within 0.2°.
3. **Expand to the whole question.** `expand_region_to_block()` works on a 1400 px copy: it first absorbs every text line overlapping the model box by at least 25%, then merges adjacent continuation lines within `max(original gap threshold, 0.03 × page height)` and maps coordinates back to the 4K frame. This keeps multi-line stems, final sub-questions and diagrams intact.
4. **Pre-scale, rotate and crop.** `deskew_question_image()` pre-scales the working crop to a maximum height of 1600 px, then rotates with `INTER_CUBIC`. Compared with running LANCZOS4 directly on the 4K original, this is roughly twice as fast with no loss in delivered clarity. On a synthetic 4K page, deskew takes about 531 ms, block expansion about 141 ms and a 15° skew estimate about 241 ms.

The result on screen: the interactive whiteboard fills the left, and the upright, complete question sits in the card at the top of the right-hand rail with a small badge reading “已校正 X.X° · 点击放大”.

## Why not let the model return a box only?

A bounding box from a VLM is approximate and axis-aligned. If the page is tilted, an axis-aligned box either clips the corners of the text block or includes a large wedge of blank paper. Asking for the angle gives the local pipeline a compact parameter to refine, and lets the crop happen in the deskewed coordinate system — which is both more accurate and cheaper than asking the model for a polygon.

## Why not do everything locally?

Classical skew estimation works well on clean text, but a page with diagrams, mixed handwriting and a chemistry apparatus can defeat a projection peak. The VLM is good at saying which region is the question and roughly how it is turned; the projection estimator is good at sub-degree precision on clean text. Fusing them covers each method’s weak spot.

## Failure modes we watch

- **Page almost blank, or one line of text:** projection peak is weak; the model angle gets more weight.
- **Multiple columns:** a global angle can flip by 90° if the mask is confused; the model angle bounds and re-orients the search.
- **Extreme perspective (photographed at a steep side angle):** pure rotation is not enough; a future release will add a four-point perspective warp.
- **Very dark or glossy paper:** line-mask contrast threshold needs care; round 8’s 480/1400 px working copies keep CPU cost low at the expense of some fine-line detail, which is why the final crop still comes from the 4K frame.

*AITutorAir is Apache-2.0 open source: https://github.com/TerraShrine/AITutorAir · r10 release: https://github.com/TerraShrine/AITutorAir/releases/tag/v0.1.0-r10*