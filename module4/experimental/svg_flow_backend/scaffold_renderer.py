"""Generate a metadata scaffold strictly from flow_layout geometry."""

from __future__ import annotations

from copy import deepcopy
from pathlib import Path
from typing import Any
import xml.etree.ElementTree as ET

from .models import ParsedTemplate
from .template_parser import SVG_NS, _load_svg


ET.register_namespace("", SVG_NS)


def _format(value: float) -> str:
    return f"{float(value):.4f}".rstrip("0").rstrip(".")


def _set_box(element: ET.Element, bbox: dict[str, Any]) -> None:
    for key in ("x", "y", "width", "height"):
        element.set(key, _format(float(bbox[key])))


def build_scaffold_tree(
    template: ParsedTemplate,
    layout: dict[str, Any],
    *,
    mode: str = "debug",
) -> ET.ElementTree:
    """Instantiate template surfaces; do not populate paper text or images."""
    if mode not in {"debug", "clean"}:
        raise ValueError("mode must be 'debug' or 'clean'")
    root = deepcopy(_load_svg(template.svg_path))
    root.set("data-p2p-artifact-type", "scaffold_instance")
    root.set("data-p2p-layout-schema-version", layout["schema_version"])
    root.set("data-p2p-scaffold-mode", mode)
    root.set("data-p2p-geometry-source", "flow_layout.json")
    layout_slot_by_id = {slot["slot_id"]: slot for slot in layout["slots"]}

    for group in root.iter():
        if group.get("data-p2p-slot") != "true":
            continue
        slot_id = group.get("data-p2p-slot-id")
        value = layout_slot_by_id[slot_id]
        bbox = value["bbox"]
        group.set("data-p2p-scaffold-slot-id", slot_id)
        group.set("data-p2p-placement", value["placement"])
        group.set("data-p2p-section-id", value["section_id"] or "unassigned")
        group.set("data-p2p-content-type", value["content_type"] or "unassigned")
        for key in ("x", "y", "width", "height"):
            group.set(f"data-p2p-final-{key}", _format(float(bbox[key])))
        for child in group.iter():
            if child.get("data-p2p-slot-box") == "true":
                _set_box(child, bbox)
            decoration = child.get("data-p2p-slot-decoration")
            if decoration == "left-bar":
                child.set("x", _format(float(bbox["x"])))
                child.set("y", _format(float(bbox["y"])))
                child.set("height", _format(float(bbox["height"])))
            elif decoration == "top-bar":
                child.set("x", _format(float(bbox["x"])))
                child.set("y", _format(float(bbox["y"])))
                child.set("width", _format(float(bbox["width"])))

    for child in list(root):
        if child.get("data-p2p-debug-overlay") == "true":
            root.remove(child)
    if mode == "debug":
        overlay = ET.SubElement(
            root,
            f"{{{SVG_NS}}}g",
            {
                "data-p2p-debug-overlay": "true",
                "font-family": "Arial, sans-serif",
                "fill": "#14213d",
            },
        )
        for value in layout["slots"]:
            bbox = value["bbox"]
            slot_group = ET.SubElement(
                overlay,
                f"{{{SVG_NS}}}g",
                {"data-p2p-debug-label-for": value["slot_id"]},
            )
            ET.SubElement(
                slot_group,
                f"{{{SVG_NS}}}rect",
                {
                    "x": _format(bbox["x"]),
                    "y": _format(bbox["y"]),
                    "width": _format(bbox["width"]),
                    "height": _format(bbox["height"]),
                    "fill": "none",
                    "stroke": "#e85d04",
                    "stroke-width": "1.2",
                    "stroke-dasharray": "5 3",
                    "pointer-events": "none",
                },
            )
            labels = [
                f"slot: {value['slot_id']}",
                f"section: {value['section_id'] or 'unassigned'}",
                f"type: {value['content_type'] or 'unassigned'} · "
                f"{value['placement']}",
                (
                    f"bbox: {_format(bbox['x'])}, {_format(bbox['y'])}, "
                    f"{_format(bbox['width'])}, {_format(bbox['height'])}"
                ),
            ]
            label_y = float(bbox["y"]) + (
                8.0 if value["placement"] == "anchored" else 32.0
            )
            for index, label in enumerate(labels):
                text = ET.SubElement(
                    slot_group,
                    f"{{{SVG_NS}}}text",
                    {
                        "x": _format(float(bbox["x"]) + 7.0),
                        "y": _format(label_y + index * 6.2),
                        "font-size": "4.3",
                        "font-weight": "700" if index == 0 else "400",
                        "fill": (
                            "#f8fafc"
                            if value["placement"] == "anchored"
                            else "#14213d"
                        ),
                    },
                )
                text.text = label
    for element in root.iter():
        if element.text is not None and not element.text.strip():
            element.text = None
        if element.tail is not None and not element.tail.strip():
            element.tail = None
    tree = ET.ElementTree(root)
    ET.indent(tree, space="  ")
    return tree


def render_scaffold(
    template: ParsedTemplate,
    layout: dict[str, Any],
    output_path: str | Path,
    *,
    mode: str = "debug",
) -> Path:
    """Write an XML-valid scaffold instance."""
    path = Path(output_path).expanduser().resolve()
    path.parent.mkdir(parents=True, exist_ok=True)
    tree = build_scaffold_tree(template, layout, mode=mode)
    tree.write(path, encoding="utf-8", xml_declaration=True)
    return path
