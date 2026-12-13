"""Compare two visual-review ZIP artifacts without implicitly approving a baseline.

Usage: python scripts/compare_visuals.py approved.zip candidate.zip
Requires Pillow (pip install Pillow). Output is a review report, not release approval.
"""
import argparse
import io
import json
from pathlib import Path
from zipfile import ZipFile
from PIL import Image, ImageChops


def index(archive):
    result = {}
    for info in archive.infolist():
        if not info.filename.endswith('.png') or info.is_dir():
            continue
        name = Path(info.filename).name
        if name in result:
            raise ValueError(f'Duplicate screenshot: {name}')
        if info.file_size > 30 * 1024 * 1024:
            raise ValueError(f'Screenshot too large: {name}')
        result[name] = info
    return result


def compare(baseline, candidate):
    rows = []
    with ZipFile(baseline) as old_archive, ZipFile(candidate) as new_archive:
        old, new = index(old_archive), index(new_archive)
        for name in sorted(old.keys() | new.keys()):
            if name not in old or name not in new:
                rows.append({'name': name, 'status': 'added' if name in new else 'missing'})
                continue
            with Image.open(io.BytesIO(old_archive.read(old[name]))) as old_img, Image.open(io.BytesIO(new_archive.read(new[name]))) as new_img:
                a, b = old_img.convert('RGB'), new_img.convert('RGB')
                if a.size != b.size:
                    rows.append({'name': name, 'status': 'size_changed', 'before': a.size, 'after': b.size})
                    continue
                diff = ImageChops.difference(a, b)
                channels = diff.split()
                mask = ImageChops.lighter(ImageChops.lighter(channels[0], channels[1]), channels[2])
                count = a.width * a.height - mask.histogram()[0]
                rows.append({'name': name, 'status': 'changed' if count else 'identical',
                             'changed_pixels': count, 'changed_percent': round(count * 100 / (a.width * a.height), 3)})
    return rows


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('baseline')
    parser.add_argument('candidate')
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    rows = compare(args.baseline, args.candidate)
    report = json.dumps({'review_required': any(r['status'] != 'identical' for r in rows),
                         'screenshots': rows}, ensure_ascii=False, indent=2)
    if args.output:
        args.output.write_text(report + '\n', encoding='utf-8')
    else:
        print(report)
