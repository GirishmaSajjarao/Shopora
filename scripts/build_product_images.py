from pathlib import Path
import json
import re

from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parents[1]
STAGE = ROOT / 'image-staging'
OUTPUT = ROOT / 'frontend' / 'assets'
GROUPS = (
    ('headphones bluetooth-speaker power-bank keyboard mouse smartphone phone-case charging-dock screen-protector notebook-computer laptop-stand laptop-sleeve usb-hub backpack watch wallet sunglasses plain-tee cotton-shirt denim-jacket', 5),
    ('classic-tee linen-dress running-shoes sneakers sandals loafers steel-bottle yoga-mat dumbbells water-bottle resistance-bands french-press coffee-maker cookware-set dinner-set storage-jar blender toaster kettle air-fryer', 5),
    ('python-guide design-handbook novel science-handbook face-wash moisturizer shampoo sunscreen coffee-beans tea oats mixed-nuts office-chair side-table bookshelf desk puzzle board-game building-blocks toy-car paper-notebook pen-set desk-organizer planner silver-laptop', 5),
)
SPECIAL = 'aerobook-laptop soundwave-headphones urban-backpack cotton-tee signature-steel-bottle coffee-press python-handbook daily-moisturizer aerobook-angle aerobook-side soundwave-side urban-rear'
FEATURED = {
    'AeroBook Laptop': 'aerobook-laptop', 'SoundWave Headphones': 'soundwave-headphones',
    'Urban Backpack': 'urban-backpack', 'Cotton Tee': 'cotton-tee', 'Steel Bottle': 'signature-steel-bottle',
    'Coffee Press': 'coffee-press', 'Python Handbook': 'python-handbook', 'Daily Moisturizer': 'daily-moisturizer',
}
GALLERIES = {'aerobook-laptop': ['aerobook-angle','aerobook-side'], 'soundwave-headphones': ['soundwave-side'], 'urban-backpack': ['urban-rear']}
CATEGORIES = {
    'Electronics':'headphones','Mobiles':'smartphone','Laptops':'notebook-computer','Fashion':'denim-jacket',
    'Footwear':'running-shoes','Home and Kitchen':'dinner-set','Beauty':'moisturizer','Sports':'dumbbells',
    'Books':'design-handbook','Grocery':'coffee-beans','Furniture':'office-chair','Accessories':'watch',
    'Toys and Games':'building-blocks','Appliances':'kettle','Office Supplies':'desk-organizer',
}
VARIANTS = [
    ('smartphone','phone-case','charging-dock','screen-protector','notebook-computer','laptop-stand'),
    ('running-shoes','sneakers','sandals','loafers','moisturizer','sunscreen'),
]
MORE_VARIANTS = (
    ('headphones','bluetooth-speaker','power-bank','keyboard','mouse','laptop-sleeve'),
    ('usb-hub','backpack','watch','wallet','sunglasses','cotton-shirt'),
    ('denim-jacket','classic-tee','linen-dress','yoga-mat','dumbbells','water-bottle'),
    ('resistance-bands','coffee-maker','cookware-set','dinner-set','storage-jar','blender'),
    ('toaster','kettle','air-fryer','python-guide','design-handbook','novel'),
    ('science-handbook','face-wash','shampoo','coffee-beans','tea','oats'),
    ('mixed-nuts','office-chair','side-table','bookshelf','desk','puzzle'),
    ('board-game','building-blocks','toy-car','paper-notebook','pen-set','desk-organizer'),
    ('planner','sandals'),
)
TIERS = ('essential','select','plus','signature')


def crop_sheet(name, subjects, columns):
    rows = len(subjects) // columns
    with Image.open(STAGE / f'{name}.png') as original:
        sheet = original.convert('RGB')
    width, height = sheet.size
    for index, subject in enumerate(subjects):
        if subject is None:
            continue
        row, column = divmod(index, columns)
        box = (round(column*width/columns)+3,round(row*height/rows)+3,
               round((column+1)*width/columns)-3,round((row+1)*height/rows)-3)
        tile = sheet.crop(box)
        tile = ImageOps.pad(tile,(320,320),color=tile.getpixel((5,5)))
        tile.save(OUTPUT / 'images' / 'products' / f'{subject}.webp', 'WEBP', quality=84, method=6)
    return set(subjects) - {None}


def url(key):
    return f'/assets/images/products/{key}.webp'


def product_key(row):
    name = row['name']
    if name in FEATURED:
        return FEATURED[name], ''
    match = re.match(r'^(.*?)\s+\S+\s+(Studio|Essential|Select|Plus|Signature)$',name)
    if match:
        name, tier = match.groups()
    else:
        tier = ''
    if name == 'Notebook':
        return ('notebook-computer' if row['category']=='Laptops' else 'paper-notebook'), tier.lower()
    return re.sub(r'[^a-z0-9]+','-',name.lower()).strip('-'), tier.lower()


def main():
    (OUTPUT / 'images' / 'products').mkdir(parents=True,exist_ok=True)
    keys = set()
    for index, (subjects, columns) in enumerate(GROUPS):
        keys.update(crop_sheet(f'sheet{index}',subjects.split(),columns))
    keys.update(crop_sheet('special',SPECIAL.split(),4))
    for index, families in enumerate(VARIANTS):
        if (STAGE / f'extra{index}.png').is_file():
            keys.update(crop_sheet(f'extra{index}',[None if (key,tier)==('sandals','signature') else f'{key}-{tier}' for key in families for tier in TIERS],4))
    for index, families in enumerate(MORE_VARIANTS):
        if (STAGE / f'more{index}.png').is_file():
            keys.update(crop_sheet(f'more{index}',[
                None if key=='sandals' and tier!='signature' else f'{key}-{tier}'
                for key in families for tier in TIERS
            ],4))
    with Image.open(STAGE / 'hero.png') as original:
        hero = original.convert('RGB')
        hero.thumbnail((1280,950))
        hero.save(OUTPUT / 'hero.webp','WEBP',quality=83,method=6)
        hero.thumbnail((640,480))
        hero.save(OUTPUT / 'hero-mobile.webp','WEBP',quality=80,method=6)

    catalogue = json.loads((ROOT / 'catalogue-input.tmp').read_text(encoding='utf-8-sig'))
    records = {}
    for row in catalogue:
        key,tier = product_key(row)
        selected = f'{key}-{tier}' if f'{key}-{tier}' in keys else key
        if selected not in keys:
            print('Unmapped product:', row['id'], repr(row['name']), repr(key))
            continue
        records[str(row['id'])] = {
            'product_id':row['id'], 'product_name':row['name'], 'category':row['category'],
            'primary_image':url(selected), 'gallery_images':[url(view) for view in GALLERIES.get(selected,[])],
            'image_alt':f"Illustration of {row['name']}", 'image_source':'Original OpenAI-generated Shopora imagery',
            'attribution':'Shopora visual catalogue', 'license':'Original generated project asset. No external stock license.',
            'illustrative_image':True, 'illustration_family':key,
        }
    (OUTPUT / 'product_images.json').write_text(json.dumps({'products':records,'categories':{k:url(v) for k,v in CATEGORIES.items()}},
        ensure_ascii=False,separators=(',',':')),encoding='utf-8')
    referenced = {row['primary_image'] for row in records.values()}
    referenced.update(gallery for row in records.values() for gallery in row['gallery_images'])
    referenced.update(url(key) for key in CATEGORIES.values())
    for key in keys:
        if url(key) not in referenced:
            (ROOT / 'frontend' / url(key).lstrip('/')).unlink(missing_ok=True)
    print('Mapped', len(records), 'of', len(catalogue), 'products')


if __name__ == '__main__':
    main()
