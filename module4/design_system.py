"""Single deterministic typography design system for Module 4.

Font sizes must be sourced from this module. Templates may constrain text
measure width and must declare compatible readability floors, but they do not
select or scale font sizes.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from module4.text_measurement import TypographyStyle


DESIGN_SYSTEM_ID: Final = "paper2poster.a0"
DESIGN_SYSTEM_VERSION: Final = "1.0.0"


@dataclass(frozen=True, slots=True)
class FontRole:
    default_size_pt: float
    minimum_size_pt: float
    line_height_ratio: float


FONT_ROLES: Final[dict[str, FontRole]] = {
    "poster_title": FontRole(80.0, 72.0, 1.10),
    "section_header": FontRole(36.0, 32.0, 1.18),
    "body": FontRole(24.0, 24.0, 1.28),
    "bullet": FontRole(24.0, 24.0, 1.28),
    "caption": FontRole(18.0, 18.0, 1.22),
}

CONTENT_FONT_ROLE: Final[dict[str, str]] = {
    "section_title": "section_header",
    "section_lede": "body",
    "problem_statement": "body",
    "bullet_list": "bullet",
    "method_steps": "bullet",
    "equation_callout": "body",
    "key_number": "body",
    "comparison": "body",
    "result_highlight": "body",
    "figure_annotation": "body",
    "figure_caption": "caption",
    "takeaway": "body",
    # Compatibility with already-generated Module 3 v1 artifacts.
    "headline": "body",
    "bullet": "bullet",
    "caption": "caption",
}

CONTENT_WEIGHT: Final[dict[str, int]] = {
    "section_title": 700,
    "section_lede": 600,
    "problem_statement": 600,
    "bullet_list": 400,
    "method_steps": 400,
    "equation_callout": 700,
    "key_number": 700,
    "comparison": 400,
    "result_highlight": 700,
    "figure_annotation": 400,
    "figure_caption": 400,
    "takeaway": 700,
    "headline": 600,
    "bullet": 400,
    "caption": 400,
}

CONTENT_BLOCK_GAP_PT: Final[dict[str, float]] = {
    "section_title": 10.0,
    "section_lede": 8.0,
    "problem_statement": 8.0,
    "bullet_list": 6.0,
    "method_steps": 6.0,
    "equation_callout": 8.0,
    "key_number": 8.0,
    "comparison": 6.0,
    "result_highlight": 8.0,
    "figure_annotation": 6.0,
    "figure_caption": 0.0,
    "takeaway": 8.0,
    "headline": 8.0,
    "bullet": 6.0,
    "caption": 0.0,
}


def font_role_for_content(content_kind: str) -> str:
    """Return the design-system role for a Module 3 content kind."""
    return CONTENT_FONT_ROLE[content_kind]


def font_role(role: str) -> FontRole:
    """Return one immutable typography role."""
    return FONT_ROLES[role]


def typography_style(
    content_kind: str,
    *,
    font_family: str,
    use_minimum: bool = False,
) -> TypographyStyle:
    """Build a style using only design-system font sizes.

    The current engine does not invoke ``use_minimum`` automatically. It is
    exposed for deterministic feasibility measurement and future explicit
    policies; no caller may select a value below the role minimum.
    """
    role_name = font_role_for_content(content_kind)
    role = font_role(role_name)
    size = role.minimum_size_pt if use_minimum else role.default_size_pt
    return TypographyStyle(
        font_family=font_family,
        font_size=size,
        font_weight=CONTENT_WEIGHT[content_kind],
        line_height=round(size * role.line_height_ratio, 3),
        alignment="left",
        block_gap=CONTENT_BLOCK_GAP_PT[content_kind],
    )


def design_system_snapshot() -> dict[str, object]:
    """Return a serializable audit snapshot, never an authoring override."""
    return {
        "id": DESIGN_SYSTEM_ID,
        "version": DESIGN_SYSTEM_VERSION,
        "font_roles": {
            name: {
                "default_size_pt": role.default_size_pt,
                "minimum_size_pt": role.minimum_size_pt,
            }
            for name, role in FONT_ROLES.items()
        },
    }
