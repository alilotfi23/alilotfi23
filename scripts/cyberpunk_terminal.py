"""Recolor upstream terminal SVGs without changing content or skill icon colors."""
import re
import sys
from pathlib import Path
import xml.etree.ElementTree as ET

PALETTE = {
    "#292929": "#00f4df",
    "#1e1e1e": "#080b13",
    "#3a3a3a": "#101b28",
    "#ff5f56": "#ff559e",
    "#ffbd2e": "#f9ed45",
    "#27c93f": "#00f4df",
    "#a8a8a8": "#a2b3c8",
    "#98c379": "#00f4df",
    "#61afef": "#ff559e",
    "#c5c8c6": "#e8f4ff",
    "#4b5263": "#41596e",
    "#8b949e": "#a2b3c8",
    "#56b6c2": "#00f4df",
    "#e5c07b": "#f9ed45",
    "#c678dd": "#ff559e",
    "#3fb950": "#00f4df",
    "#d19a66": "#f9ed45",
    "#5c6370": "#70869d",
    "#26a641": "#00adad",
    "#39d353": "#00f4df",
    "#006d32": "#1c7182",
    "#0e4429": "#21404d",
    "#2d333b": "#253240"
}

def recolor(svg):
    def tag_recolor(match):
        tag = match.group(0)
        tag = re.sub(r'\b(fill|stroke)="(#[0-9a-fA-F]{6})"', lambda m: f'{m[1]}="{PALETTE.get(m[2].lower(), m[2])}"', tag)
        return re.sub(r'rx="(?:10|8)"', 'rx="2"', tag)
    svg = re.sub(r'<(?!path\b)[a-zA-Z][^>]*>', tag_recolor, svg)
    return re.sub(r'MacBook(?:[- ]Pro)?', 'Debian', svg, flags=re.I)

def main():
    source, target, kind = sys.argv[1:]
    svg = Path(source).read_text(encoding="utf-8")
    root = ET.fromstring(svg)
    assert root.tag.endswith("}svg") or root.tag == "svg", "Expected an SVG"
    markers = ("0:profile", "1:stats", "2:streak", "3:graph", "4:langs") if kind == "dashboard" else ("terraform", "ansible", "docker")
    assert all(t in svg.lower() for t in markers), "Unexpected upstream SVG"
    assert re.search(r'MacBook(?:[- ]Pro)?|Debian', svg, flags=re.I), "Missing hostname"
    result = recolor(svg)
    ET.fromstring(result)
    assert "#00f4df" in result and "#080b13" in result, "Missing cyberpunk colors"
    Path(target).write_text(result, encoding="utf-8")

if __name__ == "__main__":
    main()
