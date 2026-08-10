# Editorial Styled Background Request

Generate only `styled_background_editorial.png`. This is a background/style layer,
not a poster and not a source of scientific content.

Inputs:

- style base: `evaluation/svg-flow-visual-design-v0/react/content-locked-mockups/style_base.png`
- editable mask: `evaluation/svg-flow-visual-design-v0/react/content-locked-mockups/editable_style_mask.png` — white pixels may change; black pixels must remain exactly as the style base
- content-locked reference: `evaluation/svg-flow-visual-design-v0/react/content-locked-mockups/content_locked_reference.png` — context only; do not transcribe or redraw its content
- context: `evaluation/svg-flow-visual-design-v0/react/visual_design_context.json`

Direction: Explore a more editorial rhythm inside editable pixels through surface grouping, color cadence, and reading-path cues, without changing any protected content or geometry.

Preserve the exact input pixel dimensions. Modify only white mask pixels. Do not
generate or reproduce title, authors, prose, numbers, labels, captions,
annotations, figures, tables, logos, QR codes, scientific diagrams, or data.
Protected black-mask pixels must remain the supplied style-base pixels. Use a
restrained blue palette, white or pale-blue surfaces, subtle borders/dividers,
purposeful whitespace, and flat effects implementable with SVG rectangles,
lines, fills, and strokes. No new panels, no geometry changes, no gradients,
shadows, textures, icons, illustrations, or watermark.

The returned PNG is not a final poster. Paper2Poster will hard-clip it through
the editable mask and deterministically overlay exact validated content.
