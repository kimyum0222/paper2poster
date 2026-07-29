# Rendering Design Specification

## Overview

This document defines the rendering design specification for the Paper2Poster system.

The purpose is to guide the poster rendering module to transform a structured poster specification into a professional academic poster.

This specification defines:

- Canvas configuration
- Poster layout templates
- Visual hierarchy
- Typography system
- Color system
- Spacing rules
- Poster component structure
- Figure and table placement rules

This specification does NOT define:

- Paper understanding
- Scientific contribution extraction
- Content generation
- Research narrative planning

Those responsibilities belong to previous modules.

---

# 1. Canvas Specification

## Default Canvas

The default poster format is:

```yaml
canvas:

  orientation:
    landscape

  size:

    width:
      1189mm

    height:
      841mm

  standard:
    A0
Motivation
A0 landscape is selected as the default academic poster format because:
It is widely used in international academic conferences.
The horizontal layout naturally supports multi-column scientific storytelling.
It provides enough space for large scientific figures.
The reading order matches common English academic reading patterns.
Default reading direction:
Left → Right

Top → Bottom
2. Global Layout System
Poster Hierarchy
The poster rendering hierarchy follows:
Poster

 ├── Header Area

 │     ├── TitleBlock
 │     ├── AuthorBlock
 │     ├── AffiliationBlock
 │     └── LogoBlock


 ├── Main Content Area

 │     ├── Column

 │     │      ├── SectionBlock

 │     │      │       ├── SectionHeader

 │     │      │       ├── TextBlock

 │     │      │       ├── FigureBlock

 │     │      │       ├── TableBlock

 │     │      │       └── HighlightBlock


 └── Footer Area

       └── TakeawayBlock
3. Layout Templates
The renderer supports three predefined poster templates.
The template should be selected according to the paper characteristics.
Template 1: Dense Three Column Academic Poster
Description
Default template for machine learning and computer science papers.
Suitable for:
NeurIPS
ICML
CVPR
ACL
ICLR
AAAI
Recommended usage:
80% of papers
Characteristics:
Three vertical columns
High figure density
Modular sections
Strong visual storytelling
Figure-first design
Structure
------------------------------------------------

                 TITLE AREA

------------------------------------------------


+----------------+----------------+----------------+
|                |                |                |
|   Column 1     |   Column 2     |   Column 3     |
|                |                |                |
| Motivation     | Method         | Results        |
|                |                |                |
| Problem        | Framework      | Analysis       |
|                |                |                |
| Evidence       | Main Figure    | Ablation       |
|                |                |                |
+----------------+----------------+----------------+


------------------------------------------------

                KEY TAKEAWAYS

------------------------------------------------
Column Organization
Column 1: Motivation and Problem
Purpose:
Explain why the research problem matters.
Recommended blocks:
Problem

Motivation

Observation

Research Question

Existing Limitation
Content style:
concise statements
problem visualization
motivating examples
Column 2: Method and Main Contribution
Purpose:
Show the core scientific contribution.
Recommended blocks:
Key Idea

Method Overview

Architecture

Algorithm

Pipeline Figure
Priority:
Main Figure > Text
The central method figure should occupy:
40%-50%
of column area
Column 3: Results and Analysis
Purpose:
Demonstrate effectiveness.
Recommended blocks:
Experiments

Quantitative Results

Ablation Study

Analysis

Conclusion
Priority:
Results Figure > Table > Text
Template 2: Central Method Poster
Description
Method-focused layout.
Suitable for:
New architectures
New algorithms
Framework papers
System papers
Structure
------------------------------------------------

                    TITLE

------------------------------------------------


                 Motivation


                    ↓


        +-----------------------+

        |                       |

        |    Main Method        |

        |       Figure          |

        |                       |

        +-----------------------+


          Experiments


          Results


          Analysis


------------------------------------------------

             Key Takeaways

------------------------------------------------
Design Principle
The main contribution should dominate visual attention.
Recommended:
Main Figure:

40%-60%

of poster area
Template 3: Story Flow Poster
Description
Narrative-driven layout.
Suitable for:
Concept papers
Survey papers
Interdisciplinary research
Structure
------------------------------------------------

                    TITLE

------------------------------------------------


Problem


    ↓


Insight


    ↓


Solution


    ↓


Evidence


    ↓


Impact


------------------------------------------------
Design Principle
The poster should read like a scientific story.
Each stage should contain:
One key message
One supporting visualization
One takeaway
4. Visual Design System
Typography
Default typography:
typography:


  title:

    size:
      80pt

    minimum:
      72pt

    weight:
      bold


  section_header:

    size:
      36pt

    minimum:
      32pt

    weight:
      bold


  body_text:

    size:
      24pt

    minimum:
      24pt


  bullet_text:

    size:
      24pt

    minimum:
      24pt


  caption:

    size:
      18pt

    minimum:
      18pt

The code design system in `module4/design_system.py` is the only operational
font-size source. Templates may constrain maximum text measure width and
declare matching readability floors, but they cannot scale or override font
sizes. Typography feasibility must fail before SVG generation when immutable
text cannot fit at the design-system size; text may never be truncated,
rewritten, deleted, or shrunk below a minimum.
Typography Rules
Avoid:
Long paragraphs
Full paper text
Small unreadable fonts
Prefer:
Short statements
Bullet points
Highlighted keywords
Maximum recommended paragraph length:
5-6 lines
Color System
Default academic style:
color:


  background:

    white


  primary:

    dark_blue


  secondary:

    light_gray


  accent:

    highlight_color
Color Usage
Background:
Entire poster
Primary:
Title

Section headers

Important labels
Accent:
Important results

Key numbers

Main contribution
Secondary:
Separators

Panels

Supporting elements
5. Spacing System
Default spacing:
spacing:


  page_margin:

    50mm


  section_gap:

    30mm


  element_gap:

    15mm


  paragraph_gap:

    10mm
Alignment Rules
All elements should follow:
Left alignment

Consistent baseline

Equal spacing
Avoid:
Random placement
Uneven margins
Misaligned figures
6. Poster Component System
All visual elements are represented as PosterElement.
PosterElement


├── TitleBlock

├── AuthorBlock

├── AffiliationBlock

├── SectionHeader

├── TextBlock

├── BulletList

├── FigureBlock

├── TableBlock

├── HighlightBlock

├── CaptionBlock

└── TakeawayBlock
7. Component Specification
TitleBlock
Purpose:
Display poster title.
Properties:
TitleBlock:

  content:

    title

AuthorBlock:

  content:

    authors

AffiliationBlock:

  content:

    affiliations

LogoBlock:

  content:

    optional verified local logos


  alignment:

    center


  style:

    large_font

    bold
SectionHeader
Purpose:
Represent scientific sections.
Example:
Motivation

Method

Experiments
Properties:
SectionHeader:

  font:

    36pt


  emphasis:

    high
TextBlock
Purpose:
Display explanation text.
Rules:
Maximum:

5-6 lines


Preferred:

2-4 sentences
BulletList
Purpose:
Display concise information.
Rules:
Number of bullets:

3-5


Each bullet:

one idea
FigureBlock
Purpose:
Display scientific visualization.
Supported:
Architecture diagram

Pipeline

Experiment plot

Qualitative example

Visualization
Priority:
Highest
Recommended area:
50%-60%
of poster content
TableBlock
Purpose:
Display quantitative comparison.
Rules:
Highlight best performance
Avoid excessive rows
Keep readable
HighlightBlock
Purpose:
Emphasize important findings.
Examples:
+15.2% Improvement


First method to achieve XXX
Style:
Accent background

Large number

Short message
CaptionBlock
Purpose:
Explain figures and tables.
Typography:
18pt
Rules:
One sentence preferred
Explain the key message, not every detail
8. Figure and Visualization Rules
Figure Priority
Default priority:
Main Figure

    >

Result Figure

    >

Table

    >

Text
Figure Size
Recommended:
Main contribution figure:

large


Supporting figures:

medium


Minor figures:

small
Figure Placement
Preferred:
Center column:

Main method figure


Right column:

Results figures


Left column:

Motivation examples
9. Information Density
A scientific poster should follow:
Visual Information

        >

Text Information
Recommended ratio:

figures:

  50-60%


text:

  30-40%


decoration:

  <10%
10. Rendering Constraints
Must Have
Every poster should contain:
Title

Authors

Main Research Question

Core Method

Main Evidence

Key Takeaways
Avoid
Do not generate:
Full paper paragraphs
Tiny text
More than three major columns
Excessive colors
Decorative elements without meaning
Dense tables
11. Default Rendering Policy
If no explicit user preference exists:

default:


  canvas:

    A0_landscape


  template:

    Dense_Three_Column_Academic_Poster


  style:

    Clean_Academic


  figure_priority:

    High


  text_density:

    Low


  color:

    White_background_with_dark_blue_accent
The final output should resemble a professional international conference poster.

# 12. Rendering Input Contract

Module 4 receives:

1. poster_spec.json
2. poster_content.json


poster_spec.json defines:

- selected layout template
- section hierarchy
- section priority
- space weight
- visual display role
- visual size level
- reading order


poster_content.json defines:

- immutable paper-level `poster_identity`
- source and display title
- ordered authors and affiliation links
- affiliations and optional verified logos
- section title
- headline
- bullet content
- figure reference
- table reference
- caption text

`poster_identity` is injected by deterministic code, not authored by the
Agent. `source_title`, authors, and affiliations must exactly match immutable
semantic metadata. Missing author or affiliation metadata remains empty and
produces a warning; the renderer must not infer replacement values.


Module 4 does NOT perform:

- paper understanding
- contribution extraction
- content rewriting
- narrative planning
- content selection

# 13. Template System Specification

Templates define:

- canvas size
- macro region structure
- topology kind and reading axis
- connector policy and span routes
- relative band and region ratios
- margin
- spacing
- alignment rules
- supported compositions and allowed spans
- minimum readable body and caption sizes
- maximum text measure width
- preferred visual aspect-ratio range
- minimum image coverage and focal visual area
- rendering preferences


Templates do not define:

- paper sections
- scientific content
- text
- figures
- source IDs
- final coordinates or bounding boxes
- SVG


Example:

The production templates define three different macro skeletons:

- `three_column`: header, asymmetric `28/44/28` columns, footer, and
  two-column span routes;
- `central_method`: header, a `24/52/24` center stage, a separate lower strip,
  and footer;
- `story_flow`: header, a horizontal start/middle/end path, connector-capable
  nodes, and footer.

but does not define:

left=motivation
center=method
right=result


Section assignment is decided by Module 3.

# 14. Layout Engine Rules

The Layout Engine converts four immutable contracts into geometry:
`poster_spec.json`, `poster_content.json`, `poster_assets.json`, and the
selected Template.


Rules:

1. Section extent combines macro Region capacity, priority, `space_weight`,
   composition, density target, permitted span, reading order, and
   deterministic content estimates.

2. Sparse content is capped near its estimated need instead of being stretched
   into a large full-width card; obvious low occupancy produces a warning.

3. Visual viewport geometry uses native width, height, and aspect ratio from
   `poster_assets.json`. Scientific figures default to `contain`.

4. Viewport aspect is adjusted toward the source before accepting letterbox
   loss. Layout records viewport bbox, fitted bbox, source/viewport aspect
   ratios, fit mode, and effective coverage.

5. Hero visuals must meet minimum focal visual area, effective coverage, and
   focal Region/span constraints; infeasible layouts fail explicitly.

6. The engine supports `text_only`, `visual_lead`, `text_visual_split`,
   `comparison_pair`, `result_grid`, and `highlight_with_evidence`.

7. Figures and captions remain grouped, spans use only declared adjacent
   Template span groups, and reading order is preserved.

8. Layout never modifies content, rewrites text, changes visual selection,
   generates SVG, or calls an LLM.
