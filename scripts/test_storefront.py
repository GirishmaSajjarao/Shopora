"""Playwright verification with deployed static assets and disposable Shopora API data.

Run in the backend image against the Compose frontend. API requests go to the real
FastAPI application through TestClient. SMTP is captured locally and AI is in mock mode.
"""
import argparse
from contextlib import contextmanager
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import os
from pathlib import Path
import tempfile
from threading import Thread

from fastapi.testclient import TestClient
from playwright.sync_api import expect, sync_playwright

BASE = os.environ.get('SHOPORA_TEST_FRONTEND', 'http://frontend')


def verify_storefront(api, otp, output, base):
    customer = {'email': 'browser-shopper@example.invalid', 'password': 'ShoporaSyntheticBrowser12!'}
    admin = {'email': 'browser-admin@example.invalid', 'password': 'ShoporaSyntheticAdmin12!'}
    errors = []
    failed_assets = []

    def api_route(route):
        request = route.request
        response = api.request(request.method, request.url[len(base):],
                               headers=request.headers, content=request.post_data_buffer)
        route.fulfill(status=response.status_code, body=response.content,
                      headers={name:value for name,value in response.headers.items()
                               if name.lower() in ('content-type','content-disposition')})

    def observe(page):
        page.on('pageerror', lambda error: errors.append(str(error)))
        page.on('console', lambda message: errors.append(message.text)
                if message.type == 'error' and 'Failed to load resource' not in message.text else None)
        page.on('response', lambda response: failed_assets.append(f'{response.status}: {response.url}')
                if response.status >= 400 and '/assets/' in response.url else None)
        page.route(base+'/api/**', api_route)

    def open_profile(page):
        page.get_by_role('button', name='Profile', exact=True).click()

    def fill_account(page, account):
        page.locator('#email').fill(account['email'])
        page.locator('#pass').fill(account['password'])

    def no_overflow(page):
        return page.evaluate('document.documentElement.scrollWidth <= innerWidth + 1')

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=os.getenv('SHOPORA_TEST_CHROMIUM','/usr/bin/chromium'),headless=True,
            args=['--no-sandbox','--disable-dev-shm-usage','--no-proxy-server'])
        context = browser.new_context(viewport={'width':1440,'height':950},accept_downloads=True)
        page = context.new_page()
        observe(page)
        page.goto(base, wait_until='domcontentloaded')
        expect(page.get_by_role('heading', name='Find your next favourite.')).to_be_visible()
        expect(page.locator('.categorytile')).to_have_count(15)
        expect(page.locator('#products article')).to_have_count(20)
        expect(page.locator('.hero img')).to_have_js_property('complete', True)
        assert page.locator('.hero img').evaluate('img=>img.naturalWidth > 0 && img.currentSrc.endsWith("/hero.webp")')
        first_page = page.locator('#products article img')
        assert len(set(first_page.evaluate_all("images=>images.slice(0,13).map(img=>img.src)"))) == 13
        first_page.first.scroll_into_view_if_needed()
        expect(first_page.first).to_have_js_property('complete', True)
        assert first_page.first.evaluate('img=>img.naturalWidth') == 320
        page.evaluate('scrollTo(0,0)')
        page.evaluate('document.fonts.ready')
        metrics=page.evaluate("""() => ({
          fcp: Math.round(performance.getEntriesByName('first-contentful-paint')[0]?.startTime || 0),
          loadedAssetBytes: performance.getEntriesByType('resource')
            .filter(entry=>entry.name.includes('/assets/')).reduce((sum,entry)=>sum+entry.encodedBodySize,0),
          localFontLoaded: [...document.fonts].some(face=>face.family.includes('DM Sans')&&face.status==='loaded')
        })""" )
        assert metrics['localFontLoaded'], metrics
        print('Desktop lab measurement:',metrics,flush=True)
        page.screenshot(path=output/'storefront-desktop.png')
        for width in (360,390,430,768,1024,1280,1440,1920):
            page.set_viewport_size({'width':width,'height':900})
            page.wait_for_function('document.documentElement.scrollWidth <= innerWidth + 1')
        page.set_viewport_size({'width':390,'height':844})
        page.screenshot(path=output/'storefront-mobile.png')
        page.locator('#catbar').get_by_role('button',name='Books',exact=True).click()
        expect(page.locator('#category')).to_have_value('Books')
        expect(page.locator('#products .tag').first).to_have_text('Books')
        page.set_viewport_size({'width':1440,'height':950})
        page.locator('#sort').select_option('asc')
        prices=page.locator('#products article h2').all_text_contents()
        numeric=[int(''.join(c for c in price if c.isdecimal())) for price in prices]
        assert numeric == sorted(numeric)
        page.locator('#price').select_option('1000')
        assert all(int(''.join(c for c in price if c.isdecimal()))<=1000
                   for price in page.locator('#products article h2').all_text_contents())
        page.reload(wait_until='domcontentloaded')
        expect(page.locator('#category')).to_have_value('Books')
        expect(page.locator('#sort')).to_have_value('asc')
        expect(page.locator('#price')).to_have_value('1000')
        page.get_by_role('button',name='Clear filters').click()
        expect(page.locator('#category')).to_have_value('')
        expect(page.locator('#price')).to_have_value('')
        page.locator('#catbar').get_by_role('button',name='Books',exact=True).click()
        expect(page.locator('#category')).to_have_value('Books')
        page.locator('#products [data-compare]').nth(0).click()
        page.locator('#products [data-compare]').nth(1).click()
        page.get_by_role('button',name='Compare products',exact=True).click()
        expect(page.get_by_role('dialog',name='Product comparison')).to_be_visible()
        expect(page.locator('#compareBody thead th')).to_have_count(3)
        page.keyboard.press('Escape')
        page.locator('#compareClear').click()
        search=page.locator('#globalSearch')
        search.fill('AeroBook')
        expect(page.get_by_role('option',name='AeroBook Laptop')).to_be_visible()
        search.press('ArrowDown')
        search.press('Enter')
        expect(page.get_by_role('heading',name='AeroBook Laptop',exact=True)).to_be_visible()
        assert 'product=1' in page.url
        page.reload(wait_until='domcontentloaded')
        expect(page.locator('.detail-copy .price')).to_have_text('INR 45,999')
        page.go_back()
        expect(page.locator('#category')).to_have_value('Books')
        page.go_forward()
        expect(page.get_by_role('heading',name='AeroBook Laptop',exact=True)).to_be_visible()
        page.goto(base+'/?product=2',wait_until='domcontentloaded')
        expect(page.get_by_role('heading',name='SoundWave Headphones',exact=True)).to_be_visible()
        expect(page.get_by_role('heading',name='Recently viewed',exact=True)).to_be_visible()
        page.go_back()
        expect(page.get_by_role('heading',name='AeroBook Laptop',exact=True)).to_be_visible()
        page.locator('[data-angle="1"]').click()
        expect(page.locator('#productZoom img')).to_have_attribute('src', base + '/assets/images/products/aerobook-angle.webp')
        page.get_by_role('button',name='Enlarge product image').click()
        expect(page.get_by_role('dialog')).to_be_visible()
        page.keyboard.press('Escape')
        expect(page.get_by_role('dialog')).not_to_be_visible()
        page.screenshot(path=output/'product-desktop.png')
        page.get_by_role('button', name='Dark theme').click()
        expect(page.locator('html')).to_have_attribute('data-theme','dark')
        page.reload(wait_until='domcontentloaded')
        expect(page.locator('html')).to_have_attribute('data-theme','dark')
        page.get_by_role('button', name='Dark theme').click()
        expect(page.locator('html')).to_have_attribute('data-theme','light')
        open_profile(page)
        fill_account(page, customer)
        page.get_by_role('button',name='Create account',exact=True).click()
        expect(page.locator('#code')).to_be_visible()
        expect(page.locator('#resendOtp')).to_be_disabled()
        page.locator('#code').fill(otp[customer['email']])
        page.get_by_role('button',name='Verify email',exact=True).click()
        expect(page.locator('#products article').first).to_be_visible()
        search.fill('AeroBook')
        page.get_by_role('button',name='Search',exact=True).click()
        expect(page.locator('#products h3').first).to_have_text('AeroBook Laptop')
        page.get_by_role('button',name='Save to wishlist').first.click()
        expect(page.locator('#notice')).to_have_text('Wishlist updated')
        page.get_by_role('button',name='Wishlist',exact=True).click()
        expect(page.get_by_role('heading',name='Wishlist',exact=True)).to_be_visible()
        page.get_by_role('button',name='Add to cart',exact=True).click()
        expect(page.locator('#notice')).to_have_text('Cart updated')
        page.get_by_role('button',name='Cart',exact=True).click()
        expect(page.get_by_role('heading',name='Order summary')).to_be_visible()
        page.get_by_role('button',name='Continue to checkout').click()
        page.locator('#address').fill('42 Synthetic Test Avenue')
        page.get_by_role('button',name='Review order').click()
        expect(page.get_by_role('heading',name='Review your order')).to_be_visible()
        page.get_by_role('button',name='Place simulated order').click()
        expect(page.get_by_role('heading',name='Order placed')).to_be_visible()
        page.get_by_role('button',name='View order history').click()
        expect(page.get_by_role('heading',name='Order history')).to_be_visible()
        page.get_by_role('button',name='AI assistant').click()
        expect(page.get_by_role('heading',name='Shopora assistant')).to_be_visible()
        page.get_by_role('button',name='Find laptops under',exact=False).click()
        page.get_by_role('button',name='Send',exact=True).click()
        expect(page.get_by_role('button',name='Copy response')).to_be_visible()
        page.screenshot(path=output/'assistant-desktop.png')
        page.get_by_role('button',name='Close assistant').click()
        page.get_by_role('button',name='AI assistant').click()
        expect(page.locator('#chatlog')).not_to_contain_text('AeroBook')
        page.locator('#question').fill('AeroBook Laptop')
        page.get_by_role('button',name='Send',exact=True).click()
        expect(page.get_by_role('button',name='Copy response')).to_be_visible()
        page.get_by_role('button',name='New Chat').click()
        expect(page.get_by_role('button',name='Copy response')).to_have_count(0)
        page.locator('#question').fill('AeroBook Laptop')
        page.get_by_role('button',name='Send',exact=True).click()
        expect(page.get_by_role('button',name='Copy response')).to_be_visible()
        page.get_by_role('button',name='Clear Conversation').click()
        expect(page.get_by_role('button',name='Copy response')).to_have_count(0)
        page.get_by_role('button',name='Close assistant').click()
        open_profile(page)
        page.get_by_role('button',name='My profile',exact=True).click()
        expect(page.get_by_role('heading',name='Personal information')).to_be_visible()
        page.get_by_label('Full name').fill('Synthetic browser profile')
        page.get_by_role('button',name='Save profile').click()
        expect(page.get_by_label('Full name')).to_have_value('Synthetic browser profile')
        page.get_by_role('button',name='Saved addresses').click()
        page.get_by_label('Street address').fill('41 Browser Acceptance Road')
        page.get_by_label('City').fill('Synthetic City')
        page.get_by_label('Postal code').fill('123456')
        page.get_by_role('button',name='Add address').click()
        expect(page.get_by_text('Home ? Synthetic City ? Default')).to_be_visible()
        page.get_by_role('button',name='Notifications',exact=True).click()
        expect(page.get_by_role('heading',name='Notifications')).to_be_visible()
        page.get_by_role('button',name='Mark all as read').click()
        expect(page.get_by_text('0 unread',exact=True)).to_be_visible()
        page.get_by_label('Account navigation').get_by_role('button',name='My orders',exact=True).click()
        page.get_by_text('Order details',exact=True).first.click()
        with page.expect_download() as receipt:
            page.get_by_role('button',name='Download PDF receipt').first.click()
        assert receipt.value.suggested_filename.endswith('.pdf')
        page.get_by_role('button',name='Close order').click()
        admin_auth={'Authorization':'Bearer '+api.post('/api/login',json=admin).json()['token']}
        cust_auth={'Authorization':'Bearer '+page.evaluate('sessionStorage.token')}
        order=api.get('/api/orders',headers=cust_auth).json()[0]
        assert api.put(f"/api/admin/orders/{order['id']}",headers=admin_auth,json={'status':'Delivered'}).status_code==200
        page.set_viewport_size({'width':390,'height':844})
        page.get_by_label('Account navigation').get_by_role('button',name='My orders',exact=True).click()
        page.get_by_role('button',name='Order details',exact=True).first.click()
        page.get_by_role('button',name='Request a return',exact=True).click()
        form=page.locator('form:has(button[value=quote])')
        form.get_by_label('AeroBook Laptop quantity',exact=False).fill('1')
        form.get_by_role('button',name='Continue to reason').click()
        form.get_by_label('Reason').select_option('wrong_item')
        form.get_by_label('Note').fill('The parcel contained a different item.')
        form.get_by_role('button',name='Continue to preview').click()
        expect(form.get_by_role('button',name='Send for approval')).to_be_disabled()
        form.get_by_role('button',name='Preview refund').click()
        expect(form.get_by_text('Administrator approval required.',exact=False)).to_be_visible()
        form.get_by_role('button',name='Send for approval').click()
        expect(page.locator('#notice')).to_contain_text('submitted for administrator approval')
        assert page.locator('#notice').evaluate('toast => toast.getBoundingClientRect().bottom <= document.querySelector(".floating").getBoundingClientRect().top')
        expect(page.locator('#profileMenu')).to_be_hidden()
        assert no_overflow(page)
        request=api.get('/api/refunds',headers=cust_auth).json()[0]
        assert request['reason']=='wrong_item' and request['note']=='The parcel contained a different item.'
        assert request['state']=='PENDING_APPROVAL'
        assert any(row['id']==request['id'] for row in api.get('/api/admin/refunds',headers=admin_auth).json())
        page.set_viewport_size({'width':1440,'height':950})
        another=page.context.new_page()
        observe(another)
        another.goto(base,wait_until='domcontentloaded')
        assert not another.evaluate('Boolean(sessionStorage.token)')
        page.get_by_role('button',name='AI assistant').click()
        expect(page.get_by_role('button',name='Send',exact=True)).to_be_enabled()
        held=[]
        pattern=base+'/api/chat/customer'
        page.route(pattern,lambda route:held.append(route))
        page.locator('#question').fill('Synthetic delayed turn')
        page.get_by_role('button',name='Send',exact=True).click()
        expect(page.locator('#chatStatus')).to_contain_text('preparing')
        for _ in range(20):
            if held:break
            page.wait_for_timeout(50)
        assert held
        open_profile(page)
        page.get_by_role('button',name='Sign out',exact=True).click()
        expect(page.locator('#chat')).to_be_hidden()
        expect(page.locator('#chatlog')).to_have_count(0)
        try:
            held[0].fulfill(json={'answer':'This delayed content must never render','products':[]})
        except Exception as error:
            assert 'Invalid' in str(error) or 'closed' in str(error) or 'Failed to fulfill' in str(error),str(error)
        page.unroute(pattern)
        another.close()
        open_profile(page)
        fill_account(page,customer)
        page.get_by_role('button',name='Sign in',exact=True).click()
        expect(page.get_by_role('heading',name='Find your next favourite.')).to_be_visible()
        page.get_by_role('button',name='AI assistant').click()
        expect(page.locator('#chatlog')).not_to_contain_text('This delayed content must never render')
        page.reload(wait_until='domcontentloaded')
        expect(page.locator('#chat')).to_be_hidden()
        page.get_by_role('button',name='AI assistant').click()
        expect(page.locator('#chatlog')).not_to_contain_text('Synthetic delayed turn')
        page.get_by_role('button',name='Close assistant').click()



        token=page.evaluate('sessionStorage.token')
        assert api.get('/api/admin/overview',headers={'Authorization':'Bearer '+token}).status_code==403
        open_profile(page)
        page.get_by_role('button',name='Sign out',exact=True).click()
        open_profile(page)
        fill_account(page,admin)
        page.get_by_role('button',name='Sign in',exact=True).click()
        expect(page.get_by_role('heading',name='Administration')).to_be_visible()
        expect(page.locator('#catbar')).not_to_be_visible()
        page.get_by_role('button',name='Menu',exact=True).click()
        expect(page.locator('#adminNavigation')).not_to_be_visible()
        page.get_by_role('button',name='Menu',exact=True).click()
        expect(page.locator('#adminNavigation')).to_be_visible()
        page.screenshot(path=output/'admin-desktop.png')
        page.get_by_role('button',name='Admin AI',exact=True).click()
        expect(page.get_by_role('heading',name='Admin assistant')).to_be_visible()
        page.locator('#question').fill('How many orders?')
        page.get_by_role('button',name='Send',exact=True).click()
        expect(page.get_by_role('button',name='Copy response')).to_be_visible()
        page.get_by_role('button',name='Close assistant').click()
        expect(page.locator('#adminOrderList')).to_contain_text('AeroBook Laptop')
        page.get_by_role('button',name='Users & Customers',exact=True).click()
        page.get_by_label('Search customer ID, name or email').fill(customer['email'])
        expect(page.locator('#directoryPage')).to_contain_text('1 results')
        page.get_by_role('button',name='Open customer',exact=True).click()
        expect(page.locator('#directoryDetail')).to_contain_text(customer['email'])
        page.get_by_label('Action',exact=True).select_option('suspend')
        page.locator('#customerActionForm').get_by_label('Reason').fill('Synthetic browser suspension')
        page.once('dialog',lambda dialog:dialog.accept())
        page.get_by_role('button',name='Confirm action').click()
        expect(page.locator('#customerActionStatus')).to_have_text('Action recorded.')
        expect(page.get_by_label('Action',exact=True).locator('option[value=restore]')).to_have_count(1)
        page.get_by_label('Action',exact=True).select_option('restore')
        page.locator('#customerActionForm').get_by_label('Reason').fill('Synthetic browser restoration')
        page.once('dialog',lambda dialog:dialog.accept())
        page.get_by_role('button',name='Confirm action').click()
        expect(page.locator('#customerActionStatus')).to_have_text('Action recorded.')
        page.get_by_role('button',name='Close customer').click()
        page.get_by_role('button',name='Back to administration').click()
        page.get_by_role('button',name='QA dashboard',exact=True).click()
        expect(page.get_by_role('heading',name='Quality assurance')).to_be_visible()
        expect(page.locator('.suite-grid section')).to_have_count(9)
        page.get_by_role('button',name='Run smoke checks',exact=True).click()
        expect(page.get_by_role('heading',name='Evaluation Report Center')).to_be_visible()
        expect(page.locator('#reportResults tbody tr')).to_have_count(1)
        page.get_by_role('button',name='Run smoke checks',exact=True).click()
        expect(page.locator('#reportResults tbody tr')).to_have_count(2)
        page.get_by_label('Layout').select_option('card')
        expect(page.locator('#reportResults .report-cards article')).to_have_count(2)
        page.get_by_label('Layout').select_option('folder')
        page.locator('.report-folder summary').filter(has_text='Smoke Tests').click()
        page.get_by_role('button',name='Show framework reports').click()
        expect(page.locator('#reportResults .report-cards article')).to_have_count(2)
        page.get_by_label('Layout').select_option('table')
        page.get_by_label('Search reports').fill('unlikely report match')
        expect(page.get_by_text('No reports match these filters.',exact=False)).to_be_visible()
        page.get_by_role('button',name='Clear all filters').click()
        expect(page.locator('#reportResults tbody tr')).to_have_count(2)
        for checkbox in page.locator('#reportResults input[type=checkbox]').all():
            checkbox.check()
        with page.expect_download() as bundle:
            page.get_by_role('button',name='Download ZIP').click()
        assert Path(bundle.value.path()).read_bytes().startswith(b'PK')
        page.get_by_role('button',name='Compare selected').click()
        expect(page.get_by_role('heading',name='Compare evaluation reports')).to_be_visible()
        page.get_by_role('button',name='Close comparison').click()
        page.locator('#reportResults').get_by_role('button',name='Open',exact=True).first.click()
        expect(page.locator('#reportPreview tbody tr')).to_have_count(3)
        for label, extension, signature in (
            ('JSON','json',b'{'), ('PDF','pdf',b'%PDF'),
            ('Excel','xlsx',b'PK'), ('CSV','csv',None)
        ):
            with page.expect_download() as download:
                page.locator('#reportPreview').get_by_role('button',name=label,exact=True).click()
            report=download.value
            assert report.suggested_filename.startswith('smoke_report_') and report.suggested_filename.endswith('.'+extension)
            data=Path(report.path()).read_bytes()
            assert data and (signature is None or data.startswith(signature))
        page.get_by_label('Display name').fill('Synthetic browser favorite')
        page.get_by_label('Favorite',exact=True).check()
        page.get_by_label('Archived',exact=True).check()
        page.get_by_role('button',name='Save report settings').click()
        expect(page.get_by_text('Report settings saved.')).to_be_visible()
        page.get_by_role('button',name='Close report').click()
        page.get_by_role('button',name='Archived reports',exact=True).click()
        expect(page.get_by_role('button',name='Synthetic browser favorite')).to_be_visible()
        page.get_by_role('button',name='Synthetic browser favorite').click()
        expect(page.get_by_label('Favorite',exact=True)).to_be_checked()
        page.get_by_label('Archived',exact=True).uncheck()
        page.get_by_role('button',name='Save report settings').click()
        expect(page.get_by_text('Report settings saved.')).to_be_visible()
        page.get_by_role('button',name='Close report').click()
        page.get_by_role('button',name='Active reports',exact=True).click()
        expect(page.get_by_role('button',name='Synthetic browser favorite')).to_be_visible()
        expect(page.get_by_role('button',name='Next reports')).to_be_disabled()
        page.screenshot(path=output/'quality-lab-reports-desktop.png')
        page.evaluate('scrollTo(0,0)')
        page.screenshot(path=output/'quality-lab-desktop.png')
        page.set_viewport_size({'width':390,'height':844})
        assert no_overflow(page)
        page.screenshot(path=output/'quality-lab-mobile.png')
        assert not errors, errors
        assert not failed_assets, failed_assets
        browser.close()
    print('Storefront, search, filters, gallery, theme, OTP, cart, checkout, both assistants, admin, deep links, recently viewed, QA and all four report downloads passed.')
    print('All eight viewport widths fit. No uncaught errors, unexpected console errors or failed asset responses.')


class StaticHandler(SimpleHTTPRequestHandler):
    def copyfile(self, source, outputfile):
        try:
            super().copyfile(source, outputfile)
        except (ConnectionAbortedError, ConnectionResetError, BrokenPipeError):
            pass

    def log_message(self, format, *args):
        pass


@contextmanager
def storefront_url(static_dir):
    if static_dir is None:
        yield BASE
        return
    handler = partial(StaticHandler, directory=static_dir)
    class StorefrontServer(ThreadingHTTPServer):
        request_queue_size=64
    with StorefrontServer(('127.0.0.1', 0), handler) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield f'http://127.0.0.1:{server.server_port}'
        finally:
            server.shutdown()
            thread.join()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--static-dir', type=Path, help='Serve local frontend assets on loopback')
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix='shopora-browser-db-') as directory:
        os.environ.update(DATABASE_URL='sqlite:///'+str(Path(directory)/'shopora.db'), MOCK_MODE='true',
                          EMAIL_VERIFICATION_REQUIRED='true', ADMIN_EMAIL='browser-admin@example.invalid',
                          ADMIN_PASSWORD='ShoporaSyntheticAdmin12!', JWT_SECRET='shopora-synthetic-browser-key-12345678')
        import main as application
        otp={}
        application.send_code=lambda email,code:otp.__setitem__(email,code)
        output=Path(os.getenv('SHOPORA_TEST_SCREENSHOTS','/tmp/shopora-ui-screenshots'))
        output.mkdir(exist_ok=True)
        try:
            with storefront_url(args.static_dir) as base, TestClient(application.app) as api:
                verify_storefront(api,otp,output,base)
        finally:
            application.engine.dispose()


if __name__ == '__main__':
    main()
