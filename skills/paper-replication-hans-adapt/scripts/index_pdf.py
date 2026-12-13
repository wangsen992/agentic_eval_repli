"""Local adapter for PDF-only launches; upstream inspect-paper requires a TeX tree."""
import argparse
from pathlib import Path

import paper_replication as harness


ASSET_INDEX = 'artifacts/paper_figures/asset_index.json'


def checked_pdf(project):
    manifest = harness.load_manifest(project)
    pdf = project / 'paper/task_paper.pdf'
    digest = harness.file_checksum(pdf)
    if manifest['source_mode'] != 'pdf-only' or digest != manifest['source']['checksum']:
        raise ValueError('Expected the PDF-only input recorded at bootstrap')
    return pdf, digest


def asset_index(project, digest):
    path = project / ASSET_INDEX
    data = harness.read_json(path) if path.exists() else {
        'source_mode': 'pdf-only', 'figure_assets': [],
        'page_index': 'artifacts/paper_figures/page_index.json',
    }
    if data.get('source_mode') != 'pdf-only' or data.get('pdf_sha256', digest) != digest:
        raise ValueError('Asset index does not belong to this PDF')
    data['pdf_sha256'] = digest
    return data


def register_crops(project, manifest_path, ids=None):
    _, digest = checked_pdf(project)
    data = asset_index(project, digest)
    root = (project / 'artifacts/paper_figures').resolve()
    manifest_path = manifest_path.resolve()
    manifest = harness.read_json(manifest_path)
    if not manifest_path.is_relative_to(root) or manifest['pdf_sha256'] != digest:
        raise ValueError('Stage the matching extraction under artifacts/paper_figures')
    wanted = set(ids or [])
    seen = set()
    assets = {a['resolved_path']: a for a in data['figure_assets']}
    for item in manifest['items']:
        label = item['id']
        if wanted and label not in wanted:
            continue
        path = (manifest_path.parent / item['file']).resolve()
        if label in seen or not path.is_relative_to(root) or not path.is_file():
            raise ValueError(f'Invalid crop entry: {label}')
        sha = harness.file_checksum(path)
        if sha != item['sha256']:
            raise ValueError(f'Crop checksum mismatch: {label}')
        rel = path.relative_to(project).as_posix()
        if rel in assets and assets[rel]['sha256'] != sha:
            raise ValueError(f'Register corrections at a fresh path: {rel}')
        assets[rel] = {'id': label, 'page': item['page'], 'resolved_path': rel,
                       'sha256': sha, 'source_classification': 'pdf_crop'}
        seen.add(label)
    if not seen or wanted - seen:
        raise ValueError('No crops or unknown crop ID in selection')
    data['figure_assets'] = list(assets.values())
    harness.write_json(project / ASSET_INDEX, data)


def index(project):
    pdf, digest = checked_pdf(project)
    pages = harness.render_paper_pages(project, str(pdf))['rendered_pages']
    if not pages:
        raise ValueError('Renderer produced no pages')
    inventory = {'source_mode': 'pdf-only', 'reference_pdf': 'paper/task_paper.pdf',
                 'checksum': digest, 'rendered_pages': pages,
                 'limitations': 'No TeX tree or original per-figure assets supplied.'}
    harness.write_json(project / 'spec/paper_inventory.json', inventory)
    harness.scan_source_hashes(project, pdf.parent)
    harness.write_json(project / ASSET_INDEX, asset_index(project, digest))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--project-dir', type=Path, required=True)
    parser.add_argument('--register-crops', type=Path, metavar='MANIFEST')
    parser.add_argument('--id', action='append', help='Register only this reviewed ID (repeatable)')
    args = parser.parse_args()
    if args.register_crops:
        register_crops(args.project_dir.resolve(), args.register_crops, args.id)
    elif args.id:
        parser.error('--id requires --register-crops')
    else:
        index(args.project_dir.resolve())
