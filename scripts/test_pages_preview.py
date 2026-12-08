"""Verify the public artifact under the same subdirectory as GitHub Pages."""
from pathlib import Path
from tempfile import TemporaryDirectory

from playwright.sync_api import expect, sync_playwright

from build_pages import build
from test_storefront import storefront_url


def main():
    with TemporaryDirectory(prefix='shopora-pages-test-') as temp:
        root = Path(temp)
        build(root / 'Shopora', '')
        with storefront_url(root) as origin, sync_playwright() as playwright:
            browser = playwright.chromium.launch(executable_path='/usr/bin/chromium', args=['--no-sandbox'])
            page = browser.new_page(viewport={'width':1440, 'height':900})
            errors = []
            page.on('pageerror', lambda error: errors.append(str(error)))
            page.on('requestfailed', lambda request: errors.append(request.url))
            page.on('response', lambda response: errors.append(f'{response.status} {response.url}')
                    if response.status >= 400 or '/api/' in response.url else None)
            page.goto(origin+'/Shopora/')
            expect(page.locator('#count')).to_have_text('308 products')
            expect(page.locator('#previewNotice')).to_be_visible()
            expect(page.locator('.hero img')).to_be_visible()
            page.evaluate('document.fonts.ready')
            assert page.evaluate("document.fonts.check('20px DM Sans')")
            page.locator('#globalSearch').fill('AeroBook')
            page.locator('.searchbar button[type=submit]').click()
            expect(page.locator('#products article')).to_have_count(1)
            cell = page.locator('#products article').first
            expect(cell.locator('img')).to_be_visible()
            assert cell.locator('img').evaluate("img => img.complete && img.naturalWidth > 0")
            cell.get_by_role('button', name='Save to wishlist').click()
            cell.get_by_role('button', name='Add to bag').click()
            page.get_by_role('button', name='Cart', exact=True).click()
            expect(page.get_by_text('Checkout requires a connected backend.')).to_be_visible()
            page.reload()
            page.get_by_role('button', name='Wishlist', exact=True).click()
            expect(page.get_by_role('heading', name='AeroBook Laptop')).to_be_visible()
            page.goto(origin+'/Shopora/?product=1')
            expect(page.get_by_role('heading', name='AeroBook Laptop')).to_be_visible()
            page.get_by_role('button', name='View image 2').click()
            expect(page.locator('#productZoom img')).to_have_attribute(
                'src', origin+'/Shopora/assets/images/products/aerobook-angle.webp')
            page.set_viewport_size({'width':390, 'height':844})
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth + 1')
            page.get_by_role('button', name='AI assistant').click()
            expect(page.locator('#notice')).to_have_text('The AI assistant requires a connected backend.')
            assert not errors, errors
            browser.close()
    print('Pages preview passed at /Shopora/ on desktop and mobile without API traffic or failed resources.')


if __name__ == '__main__':
    main()
