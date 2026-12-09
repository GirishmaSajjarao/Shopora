"""Build an allowlisted Pages artifact from Shopora's clean demo seed."""
import argparse
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
FRONTEND = ROOT / 'frontend'
PUBLIC_FIELDS = ('id', 'name', 'category', 'price', 'stock', 'description')


def export_catalogue():
    sys.path.insert(0, str(ROOT / 'backend'))
    with tempfile.TemporaryDirectory(prefix='shopora-public-seed-') as temp:
        os.environ.update(DATABASE_URL='sqlite:///' + str(Path(temp) / 'demo.db'),
                          MOCK_MODE='true', EMAIL_VERIFICATION_REQUIRED='false',
                          ADMIN_EMAIL='seed@example.invalid', ADMIN_PASSWORD='public-seed-unused',
                          JWT_SECRET='public-seed-unused-local-only')
        import main

        manifest = json.loads((FRONTEND / 'assets/product_images.json').read_text(encoding='utf-8'))
        try:
            products = []
            for row in sorted(main.products(), key=lambda product: product['id']):
                product = {key: row[key] for key in PUBLIC_FIELDS}
                image = manifest['products'][str(row['id'])]
                if (image['product_name'],image['category']) != (row['name'],row['category']):
                    raise ValueError(f'Image metadata mismatch for product {row["id"]}')
                product.update(primary_image=image['primary_image'], gallery_images=image['gallery_images'])
                products.append(product)
            return products
        finally:
            main.engine.dispose()


def build(output, api_origin):
    if api_origin:
        url = urlsplit(api_origin)
        if (url.scheme != 'https' or not url.hostname or url.username or url.password
                or url.path not in ('', '/') or url.query or url.fragment):
            raise ValueError('SHOPORA_API_ORIGIN must be an HTTPS origin without credentials or a path')
        api_origin = api_origin.rstrip('/')
    products = export_catalogue()
    output.mkdir(parents=True, exist_ok=False)
    for name in ('index.html', 'fallback.svg'):
        shutil.copyfile(FRONTEND / name, output / name)
    public_assets = ('base.css','shopora.css','shopora.js','report_center.js','product_images.json',
                     'hero.webp','hero-mobile.webp','fonts/dm-sans.woff2','fonts/DM-Sans-OFL.txt')
    for relative in public_assets:
        source = FRONTEND / 'assets' / relative
        target = output / 'assets' / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
    images = FRONTEND / 'assets' / 'images'
    for source in images.rglob('*.webp'):
        target = output / source.relative_to(FRONTEND)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
    (output / 'assets' / 'catalogue.json').write_text(
        json.dumps(products, ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf-8')
    (output / 'assets' / 'deployment.json').write_text(
        json.dumps({'mode': 'pages', 'apiOrigin': api_origin}) + '\n', encoding='utf-8')
    print(f'Built Pages artifact with {len(products)} demo products.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    build(args.output, os.getenv('SHOPORA_API_ORIGIN', ''))
