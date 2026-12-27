# Why the model returns a rotation angle: 4K deskew that survives any tilt

*`【角度】θ` from the vision model, fused with a local projection estimator, then a complete question block cropped upright.*

A worksheet photographed by a webcam or phone is rarely square to the frame. It might be tilted 7°, 15°, or upside down. Older capture pipelines handle this with four options — 0°, 90°, 180°, 270° — which is useless for the ordinary case of a page lying at a slight angle.

AITutorAir makes the vision model part of the measurement. Alongside the question text and region, the model is asked to return a continuous rotation angle:

```text
【角度】θ
```

θ is a float in [−180, 180], clockwise positive, and may include a decimal. The legacy `【方向】0|90|180|270` line is still accepted as a fallback. `socratic.parse_model_angle()` normalises whatever the model returns.

That angle is a good starting point, not the final word. Language models are strong at identifying the semantic block (“this is question 18, including its diagram”) but can be off by a degree or two on pure geometry. So the local pipeline treats the model angle as a prior and refines it with classical computer vision:

1. **Coarse search, ±28°.** `vision_region.estimate_skew_angle()` rotates a downscaled working copy (long side 480 px in round 8) over a coarse angular grid (2° step), scores horizontal projection sharpness of the text mask, then refines at 0.1°.
2. **Fuse.** `fuse_skew_angles()` combines the model angle with the local projection peak. On a real upside-down 4K frame, the local estimate was 4.4° and the model returned −3.5°; fusion produced 1.51°, then local refinement settled at 4.31°. On synthetic 4K pages rotated by 5°, 15°, 20°, 25° and −12°, the estimated angle error was 0.0°.
3. **Expand to the whole question.** `expand_region_to_block()` grows the model’s box to the full text block using line masks and vertical constraints, at a 1400 px working copy, then maps coordinates back to the 4K frame. This is what prevents a diagram or final sub-question from being cut off.
4. **Rotate and crop the 4K original.** `rotate_bound(expand=True)` rotates the 4K frame without loss; the final crop keeps full resolution. On the real r7 test, question 18 came out as a 1070×458 JPEG at quality 93 — sharp enough to read formulae and superscripts.

The result on screen: the interactive whiteboard fills the left, and the upright, complete question sits in the card at the top of the right-hand rail with a small badge reading “已校正 X.X° · 点击放大”.

## Why not let the model return a box only?

A bounding box from a VLM is approximate and axis-aligned. If the page is tilted, an axis-aligned box either clips the corners of the text block or includes a large wedge of blank paper. Asking for the angle gives the local pipeline a compact parameter to refine, and lets the crop happen in the deskewed coordinate system — which is both more accurate and cheaper than asking the model for a polygon.

## Why not do everything locally?

Classical skew estimation works well on clean text, but a page with diagrams, mixed handwriting and a chemistry apparatus can defeat a projection peak. The VLM is good at saying which region is the question and roughly how it is turned; the projection estimator is good at sub-degree precision on clean text. Fusing them covers each method’s weak spot.

## Failure modes we watch

- **Page almost blank, or one line of text:** projection peak is weak; the model angle gets more weight.
- **Multiple columns:** a global angle can flip by 90° if the mask is confused; the model angle bounds the search window.
- **Extreme perspective (photographed at a steep side angle):** pure rotation is not enough; a future release will add a four-point perspective warp.
- **Very dark or glossy paper:** line-mask contrast threshold needs care; round 8’s 480/1400 px working copies keep CPU cost low at the expense of some fine-line detail, which is why the final crop still comes from the 4K frame.

*AITutorAir is Apache-2.0 open source: https://github.com/TerraShrine/AITutorAir · r7 release: https://github.com/TerraShrine/AITutorAir/releases/tag/v0.1.0-r7*