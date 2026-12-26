# Editable export from an approved sketch

After approval, retain the selected concept, exact terms, source locations and assumptions. Use the same JSON geometry for SVG and PowerPoint. A running example appears below.

    python scripts/render_figure.py --spec figure.json --svg figure.svg
    python scripts/render_figure.py --spec figure.json --svg figure.svg --pptx figure.pptx

Python 3.9+ produces editable SVG with no additional dependencies. For PPTX use an environment with python-pptx. Each node is a native text-bearing shape and the straight connectors attach to both endpoints. The SVG can serve as the matching preview. For PNG use an available renderer on that SVG and inspect at the target page width. SVG connectors are fixed lines. Use a native Visio backend for a requested VSDX and report native editing checks separately.

```json
{
  "title": "Configured candidate selection",
  "caption": "Illustrative association gated by configuration.",
  "canvas": [800, 240],
  "nodes": [
    {"id": "trigger", "label": "Triggered RS", "box": [40, 75, 260, 90]},
    {"id": "candidate", "label": "Associated RS", "box": [500, 75, 260, 90], "muted": true}
  ],
  "edges": [
    {"from": "trigger", "to": "candidate", "from_side": "right", "to_side": "left",
     "kind": "association", "source": "Approved sketch and cited proposal"}
  ]
}
```

Boxes are x, y, width and height in canvas coordinates. Labels support line breaks. Straight edges attach to the top, left, bottom or right midpoint. Association and membership edges are undirected. Flow, sequence and signaling carry arrowheads. Use the caption or a separate labelled node for conditions. Verify that the lines and labels fit the intended page width and use an appropriate editor for complex geometry.
