"""Shared text metrics for the experimental SVG Flow template."""

from __future__ import annotations

from dataclasses import dataclass

from module4.design_system import font_role_for_content, typography_style

from .models import TypographyPolicy


DEFAULT_FLOW_TYPOGRAPHY_POLICY = TypographyPolicy(
    font_family="Arial Unicode MS",
    section_title_size_pt=48.0,
    section_title_font_weight=800,
    section_title_alignment="center",
    body_size_pt=36.0,
    caption_size_pt=28.0,
    header_title_size_pt=96.0,
    header_title_font_weight=800,
    header_author_min_size_pt=48.0,
    header_author_max_size_pt=56.0,
    header_affiliation_size_pt=30.0,
    header_max_title_lines=2,
    header_vertical_fill_min_ratio=0.6,
)


@dataclass(frozen=True, slots=True)
class FlowTextStyle:
    font_family: str
    font_role: str
    font_size_pt: float
    minimum_size_pt: float
    font_weight: int
    line_height_pt: float
    alignment: str


def style_for_content(
    content_kind: str,
    policy: TypographyPolicy,
) -> FlowTextStyle:
    """Resolve one fixed, non-shrinking experimental typography role."""
    base = typography_style(
        content_kind,
        font_family=policy.font_family,
    )
    role = font_role_for_content(content_kind)
    if content_kind == "section_title":
        size = policy.section_title_size_pt
        line_height = size * 1.18
        alignment = policy.section_title_alignment
        font_weight = policy.section_title_font_weight
    elif content_kind == "figure_caption":
        size = policy.caption_size_pt
        line_height = size * 1.22
        alignment = base.alignment
        font_weight = base.font_weight
    else:
        size = policy.body_size_pt
        line_height = size * 1.28
        alignment = base.alignment
        font_weight = base.font_weight
    return FlowTextStyle(
        font_family=policy.font_family,
        font_role=role,
        font_size_pt=size,
        minimum_size_pt=size,
        font_weight=font_weight,
        line_height_pt=line_height,
        alignment=alignment,
    )


__all__ = [
    "DEFAULT_FLOW_TYPOGRAPHY_POLICY",
    "FlowTextStyle",
    "style_for_content",
]
