"""Render reviewed figure/table boxes, not embedded PDF image streams.

Boxes are [left, top, right, bottom] measured on a 72-dpi pdftoppm page
(default MediaBox, no -cropbox). Page numbers start at 1. Output is 216 dpi.
"""
import argparse
import hashlib
import json
import re
import subprocess
from pathlib import Path


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def render(pdf, plan, out):
    data = json.loads(plan.read_text())
    if digest(pdf) != data['pdf_sha256']:
        raise ValueError('Plan is for a different PDF')
    items = data['items']
    if not items:
        raise ValueError('No crop boxes supplied')
    out.mkdir(parents=True, exist_ok=False)  # never mix with a previous extraction
    records = []
    for item in items:
        name = item['id']
        if not re.fullmatch(r'(fig|table)-[A-Za-z0-9]+(?:-p[0-9]+)?', name):
            raise ValueError(f'Invalid figure/table identifier: {name!r}')
        page = item['page']
        x, y, r, b = item['box']
        if not all(type(v) is int for v in (page, x, y, r, b)) or not (page >= 1 and 0 <= x < r and 0 <= y < b):
            raise ValueError(f'Invalid page or crop box for {name}')
        dest = out / ('figures' if name.startswith('fig-') else 'tables') / (name + '.png')
        dest.parent.mkdir(exist_ok=True)
        if dest.exists():
            raise ValueError(f'Duplicate ID: {name}')
        subprocess.run(['pdftoppm', '-png', '-singlefile', '-r', '216', '-f', str(page), '-l', str(page),
                        '-x', str(3*x), '-y', str(3*y), '-W', str(3*(r-x)), '-H', str(3*(b-y)),
                        str(pdf.resolve()), str(dest.with_suffix(''))], check=True)
        records.append({**item, 'file': dest.relative_to(out).as_posix(), 'sha256': digest(dest)})
    (out / 'manifest.json').write_text(json.dumps({'source': pdf.name, 'pdf_sha256': data['pdf_sha256'],
        'dpi': 216, 'coordinates': 'top-left xyxy on 72 dpi pdftoppm rendering (MediaBox)',
        'role': 'PDF-derived references, not reproduced results', 'items': records}, indent=2) + '\n')


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    for arg in ('pdf', 'plan', 'out'):
        ap.add_argument(arg, type=Path)
    args = ap.parse_args()
    render(args.pdf, args.plan, args.out)
