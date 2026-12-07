from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from retrieval import retrieve


def test_rank_exact_and_live_budget():
    products = [
        dict(id=1, name='AeroBook Laptop', category='Electronics', description='16 GB, programming', price=45999, stock=2),
        dict(id=2, name='Notebook Plus', category='Laptops', description='Computer', price=60000, stock=3),
        dict(id=3, name='Laptop Stand', category='Laptops', description='Stand', price=3000, stock=0),
    ]
    assert retrieve(products, 'What is the exact price of AeroBook Laptop?')[0]['id'] == 1
    assert [row['id'] for row in retrieve(products, 'Suggest laptops under 60k for coding')] == [1]
    products[0]['price'] = 61000
    assert retrieve(products, 'Suggest laptops under 60k for coding') == []
    assert retrieve(products, 'What is the price of nonexistent QA-ZZ-0-ZX product?') == []
