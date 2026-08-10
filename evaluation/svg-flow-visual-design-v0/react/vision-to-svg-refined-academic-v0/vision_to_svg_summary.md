# Vision-to-SVG Refined Academic V0

- Vision Interpreter: `vision-to-svg-interpreter/0.1.0`
- Compiler: `vision-to-svg-style-layer-compiler/0.1.0`
- Reconstruction mode: `style_with_locked_content_geometry`
- Mockup registration: `uniform_cover_center_crop`, confidence `0.78`
- Components: `47`
- Distribution: vector `47`, raster `0`, deferred `5`, unsupported `4`
- Scene Spec: `mockup_scene_spec.json`
- Style Layer SVG hash: `0c95847f0383ccab2b20938e264a72ad7bbc1ad3690107905fd5ad2ba1eb15c2`
- Final experimental SVG hash: `4fb0475275dceb022b3fc02961801ac7df56b8063e60446f9b2105909d558f01`
- Content and asset integrity: exact text-line identity and selected asset hashes validated.
- Layout preservation: text bboxes and figure bboxes match the accepted Flow render.
- Visual feature coverage: header gradient, panels, macro bars, badges, icons, hero/evidence frames, comparison cells, motifs.
- Preview comparison: `evaluation/svg-flow-visual-design-v0/react/vision-to-svg-refined-academic-v0/original_vs_mockup_vs_svg.png`
- Preview renderer: `pillow_scene_replay_exact_content_overlay`
- Validator: `passed`
- Tests: see `tests/test_module5_vision_to_svg_refined_academic.py`.
- Production baseline: `poster_flow.svg` was not modified.

The preview is for human inspection and does not promote this experiment into the production Module 4 renderer.
