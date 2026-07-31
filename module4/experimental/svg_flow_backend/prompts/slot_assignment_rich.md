# Flow-rich Slot Assignment

Assign every rich Content Section exactly once to a compatible flow Slot.
Preserve every block, visual, role, and grounding reference. Empty optional
Slots must be listed in `empty_slot_ids`; required Slots cannot be empty.
Choose content type and display role, but never output coordinates, SVG/XML,
asset metadata, or rewritten text.

$CONTEXT_JSON

Return JSON matching this schema:

$SCHEMA_JSON
