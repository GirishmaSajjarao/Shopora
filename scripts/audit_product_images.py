"""Audit Shopora's checked-in frontend image manifest and bitmap assets."""
import argparse
from collections import Counter, defaultdict
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path
from urllib.request import urlopen

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
FRONTEND = ROOT / 'frontend'


def audit(catalogue, report_path=None):
    manifest = json.loads((FRONTEND / 'assets/product_images.json').read_text(encoding='utf-8'))
    records = manifest['products']
    images = {}
    problems = []
    groups = defaultdict(list)

    def load_image(url):
        if url not in images:
            path = (FRONTEND / url.lstrip('/')).resolve()
            if not path.is_relative_to(FRONTEND) or not path.is_file():
                raise ValueError('image path missing or outside frontend')
            content = path.read_bytes()
            with Image.open(path) as image:
                image.load()
                thumb = image.convert('L').resize((9,8),Image.Resampling.LANCZOS)
                rgb = list(thumb.get_flattened_data() if hasattr(thumb,'get_flattened_data') else thumb.getdata())
                perceptual = sum((rgb[y*9+x]>rgb[y*9+x+1]) << (y*8+x)
                                 for y in range(8) for x in range(8))
                if image.format != 'WEBP' or min(image.size) < 240:
                    raise ValueError(f'invalid image format or dimensions {image.format} {image.size}')
                if len(content) > 180_000:
                    raise ValueError('image exceeds 180 KB budget')
            images[url] = (sha256(content).hexdigest(), len(content), perceptual)
        return images[url][0]

    for url in [*manifest['categories'].values(), '/assets/hero.webp', '/assets/hero-mobile.webp']:
        try:
            load_image(url)
        except (ValueError,OSError) as error:
            problems.append(f'{url}: {error}')
    covered = Counter()
    category_hashes = defaultdict(set)
    galleries = 0
    missing = []
    for product in catalogue:
        row = records.get(str(product['id']))
        if not row or not row.get('primary_image'):
            missing.append(product['name'])
            continue
        if (row['product_name'], row['category']) != (product['name'], product['category']):
            problems.append(f"Stale manifest metadata for {product['id']}")
        try:
            digest = load_image(row['primary_image'])
            gallery_hashes = [load_image(url) for url in row['gallery_images']]
            if len({digest, *gallery_hashes}) != len(gallery_hashes)+1:
                raise ValueError('duplicate gallery image')
        except (ValueError,OSError) as error:
            problems.append(f"{product['id']}: {error}")
            continue
        covered[product['category']] += 1
        category_hashes[product['category']].add(digest)
        groups[digest].append(row)
        galleries += bool(gallery_hashes)

    duplicates = [rows for rows in groups.values() if len(rows)>1]
    for rows in duplicates:
        if len({(row['category'],row['illustration_family']) for row in rows})>1:
            problems.append(f'Unexpected duplicate across image families: {rows[0]["primary_image"]}')
    repeats = [key for key,value in covered.items() if value>1 and len(category_hashes[key])==1]
    valid = sum(covered.values())
    primary_hashes = [images[rows[0]['primary_image']][2] for rows in groups.values()]
    similar = sum((left^right).bit_count() <= 4 for left,right in combinations(primary_hashes,2))
    lines = ['# Shopora image audit','',f'- Catalogue products: {len(catalogue)}',
             f'- Departments: {len({p["category"] for p in catalogue})}',
             f'- Products with a valid primary image: {valid}',
             f'- Distinct primary image contents: {len(groups)}',
             f'- Shared primary image groups: {len(duplicates)}',
             f'- Products with a shared primary image: {sum(map(len,duplicates))}',
             f'- Additional assignments of shared images: {valid-len(groups)}',
             f'- Missing primary assignments: {len(missing)}',
             f'- Broken references and validation problems: {len(problems)}',
             f'- Products with additional gallery views: {galleries}',
             f'- Departments using one repeated primary image: {len(repeats)}',
             f'- Referenced local image bytes: {sum(size for _,size,_ in images.values()):,}',
             f'- Distinct primary pairs flagged by perceptual similarity: {similar}',
             '', '## Coverage by department','', '| Department | Valid images | Distinct primary images |',
             '| --- | ---: | ---: |']
    lines += [f'| {key} | {value} | {len(category_hashes[key])} |' for key,value in sorted(covered.items())]
    lines += ['', '## Shared illustration groups','',
              'Demo tier names often have no distinguishing appearance or manufacturer data. Any shared images below are product-type illustrations. Distinct files are counted by SHA-256. A contact-sheet review checked the depicted product types. A 64-bit difference hash flags pairs within four bits for review. Similar silhouettes and framing, especially among variants, can trigger this threshold even where colors or design details differ.','']
    lines += [f'- {rows[0]["category"]} · {rows[0]["illustration_family"]}: {len(rows)} assignments' for rows in duplicates]
    lines += ['', 'All assets are original generated Shopora illustrations. See [image sources](IMAGE_SOURCES.md).','']
    lines += [f'- Missing: {name}' for name in missing] + [f'- {problem}' for problem in problems] + [f'- Repeated department: {key}' for key in repeats]
    if report_path is not None:
        report_path.write_text('\n'.join(lines)+'\n',encoding='utf-8')
    print('\n'.join(lines[:14]))
    return bool(missing or problems or repeats)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('catalogue',help='Path to a public products JSON snapshot or URL')
    args = parser.parse_args()
    if args.catalogue.startswith(('http://','https://')):
        with urlopen(args.catalogue,timeout=20) as response:
            catalogue = json.load(response)
    else:
        catalogue = json.loads(Path(args.catalogue).read_text(encoding='utf-8-sig'))
    raise SystemExit(audit(catalogue, ROOT / 'docs' / 'IMAGE_AUDIT_REPORT.md'))
