"""Export editable SVG and optional PPTX from an approved node and edge definition."""
import argparse
import json
import os
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET

SIDES = ('top', 'left', 'bottom', 'right')
DIRECTED = {'flow', 'sequence', 'signaling'}
RELATIONS = {'association', 'membership'}


def point(node, side):
    x, y, w, h = node['box']
    return {'top': (x+w/2, y), 'left': (x, y+h/2),
            'bottom': (x+w/2, y+h), 'right': (x+w, y+h/2)}[side]


def check(spec):
    width, height = spec['canvas']
    if any(type(v) is not int or v < 100 for v in (width, height)):
        raise ValueError('canvas requires two integer dimensions, at least 100 each')
    nodes = {}
    for node in spec['nodes']:
        key, label, box = node['id'], node['label'], node['box']
        if not re.fullmatch(r'[A-Za-z][A-Za-z0-9_-]*', key) or key in nodes:
            raise ValueError(f'invalid or duplicate node ID: {key}')
        if not label.strip() or len(box) != 4 or any(type(v) is not int for v in box):
            raise ValueError(f'{key} requires a label and four integer coordinates')
        x, y, w, h = box
        size = node.get('font_size', 22)
        if min(x, y) < 4 or min(w, h) < 24 or x+w > width-4 or y+h > height-4:
            raise ValueError(f'node {key} is outside the canvas or too small')
        if type(size) is not int or size < 12 or len(label.splitlines())*size*1.12 > h-8:
            raise ValueError(f'font or label height does not fit {key}')
        for other in nodes.values():
            ox, oy, ow, oh = other['box']
            if max(x, ox) < min(x+w, ox+ow) and max(y, oy) < min(y+h, oy+oh):
                raise ValueError(f'overlapping nodes: {key}, {other["id"]}')
        nodes[key] = node
    if not nodes:
        raise ValueError('at least one node is required')
    for edge in spec.get('edges', []):
        if edge['from'] not in nodes or edge['to'] not in nodes or edge['from'] == edge['to']:
            raise ValueError('edge endpoints must be distinct existing nodes')
        if edge['kind'] not in DIRECTED | RELATIONS:
            raise ValueError(f'unsupported edge kind: {edge["kind"]}')
        if any(edge[key] not in SIDES for key in ('from_side', 'to_side')):
            raise ValueError('edge attachment sides must be explicit')
        if point(nodes[edge['from']], edge['from_side']) == point(nodes[edge['to']], edge['to_side']):
            raise ValueError('edge endpoints must not coincide')
    return width, height, nodes


def svg(spec, layout, path):
    width, height, nodes = layout
    root = ET.Element('svg', {'xmlns': 'http://www.w3.org/2000/svg', 'width': str(width),
                             'height': str(height), 'viewBox': f'0 0 {width} {height}',
                             'font-family': 'Arial, sans-serif'})
    ET.SubElement(root, 'title').text = spec.get('title', 'RAN2 technical diagram')
    ET.SubElement(root, 'desc').text = spec.get('caption', '')
    marker = ET.SubElement(ET.SubElement(root, 'defs'), 'marker', id='arrow',
                           viewBox='0 0 10 8', refX='9', refY='4',
                           markerWidth='6', markerHeight='5', orient='auto')
    ET.SubElement(marker, 'path', d='M0 0 L10 4 L0 8 Z', fill='black')
    ET.SubElement(root, 'rect', id='background', width=str(width), height=str(height), fill='white')
    for index, edge in enumerate(spec.get('edges', []), 1):
        x1, y1 = point(nodes[edge['from']], edge['from_side'])
        x2, y2 = point(nodes[edge['to']], edge['to_side'])
        style = {'id': f'edge-{index}', 'x1': str(x1), 'y1': str(y1), 'x2': str(x2), 'y2': str(y2),
                 'stroke': 'black', 'stroke-width': '2', 'data-kind': edge['kind'],
                 'data-from': edge['from'], 'data-to': edge['to']}
        if edge['kind'] in DIRECTED:
            style['marker-end'] = 'url(#arrow)'
        elif edge['kind'] == 'membership':
            style['stroke-dasharray'] = '7 5'
        ET.SubElement(root, 'line', style)
    for key, node in nodes.items():
        x, y, w, h = node['box']
        group = ET.SubElement(root, 'g', id=f'node-{key}')
        ET.SubElement(group, 'rect', {'x': str(x), 'y': str(y), 'width': str(w), 'height': str(h),
                                     'fill': '#f2f2f2' if node.get('muted') else 'white',
                                     'stroke': 'black', 'stroke-width': '2'})
        size = node.get('font_size', 22)
        rows = node['label'].splitlines()
        label = ET.SubElement(group, 'text', {'text-anchor': 'middle', 'font-size': str(size)})
        for index, row in enumerate(rows):
            baseline = y+h/2 + size*0.34 + (index-(len(rows)-1)/2)*size*1.12
            ET.SubElement(label, 'tspan', x=str(x+w/2), y=str(baseline)).text = row
    ET.ElementTree(root).write(path, encoding='utf-8', xml_declaration=True)


def pptx(spec, layout, path):
    try:
        from pptx import Presentation
        from pptx.dml.color import RGBColor
        from pptx.enum.dml import MSO_LINE_DASH_STYLE
        from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
        from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
        from pptx.oxml.xmlchemy import OxmlElement
        from pptx.util import Pt
    except ImportError as exc:
        raise ValueError('PPTX requires python-pptx; SVG can run with Python alone.') from exc
    width, height, nodes = layout
    scale = 450 / width
    deck = Presentation()
    deck.slide_width, deck.slide_height = Pt(450), Pt(height*scale)
    slide = deck.slides.add_slide(deck.slide_layouts[6])
    shapes = {}
    for key, node in nodes.items():
        shape = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, *(Pt(v*scale) for v in node['box']))
        shapes[key], shape.name = shape, key
        shade = 242 if node.get('muted') else 255
        shape.fill.solid()
        shape.fill.fore_color.rgb = RGBColor(shade, shade, shade)
        shape.line.color.rgb = RGBColor(0, 0, 0)
        shape.line.width = Pt(1)
        text = shape.text_frame
        text.margin_left = text.margin_right = text.margin_top = text.margin_bottom = Pt(3)
        text.vertical_anchor = MSO_ANCHOR.MIDDLE
        text.text = node['label']
        for paragraph in text.paragraphs:
            paragraph.alignment = PP_ALIGN.CENTER
            paragraph.font.name = 'Arial'
            paragraph.font.size = Pt(node.get('font_size', 22)*scale)
            paragraph.font.color.rgb = RGBColor(0, 0, 0)
    for edge in spec.get('edges', []):
        start = point(nodes[edge['from']], edge['from_side'])
        end = point(nodes[edge['to']], edge['to_side'])
        link = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, *(Pt(v*scale) for v in (*start, *end)))
        link.begin_connect(shapes[edge['from']], SIDES.index(edge['from_side']))
        link.end_connect(shapes[edge['to']], SIDES.index(edge['to_side']))
        link.line.color.rgb = RGBColor(0, 0, 0)
        link.line.width = Pt(1)
        if edge['kind'] == 'membership':
            link.line.dash_style = MSO_LINE_DASH_STYLE.DASH
        if edge['kind'] in DIRECTED:
            arrow = OxmlElement('a:tailEnd')
            arrow.set('type', 'triangle')
            link.line._get_or_add_ln().append(arrow)
    deck.save(path)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--spec', type=Path, required=True)
    ap.add_argument('--svg', type=Path, required=True)
    ap.add_argument('--pptx', type=Path)
    a = ap.parse_args()
    outputs = [(a.svg, '.svg')] + ([(a.pptx, '.pptx')] if a.pptx else [])
    if any(p.suffix.lower() != ext or p.exists() or p.resolve() == a.spec.resolve() for p, ext in outputs):
        ap.error('Use separate, fresh output paths with the correct extensions.')
    try:
        spec = json.loads(a.spec.read_text(encoding='utf-8'))
        layout = check(spec)
        with TemporaryDirectory(dir=a.svg.parent) as temp:
            preview = Path(temp) / 'figure.svg'
            svg(spec, layout, preview)
            if a.pptx:
                with TemporaryDirectory(dir=a.pptx.parent) as extra:
                    deck = Path(extra) / 'figure.pptx'
                    pptx(spec, layout, deck)
                    os.replace(deck, a.pptx)
            os.replace(preview, a.svg)
    except (ValueError, TypeError, KeyError, OSError) as exc:
        ap.exit(1, f'Figure generation failed: {exc}\n')


if __name__ == '__main__':
    main()
