"""Real browser checks against Shopora; isolated synthetic accounts, no purchases."""
import os,time
from playwright.sync_api import sync_playwright, expect
NAMES=['Storefront loads','Search finds laptop','Category filter','Product details','Guest cart prompts login','Invalid login rejected','Customer login','Customer profile','Wishlist add/view','Cart add/view','Customer logout','Admin login and Quality Lab']
def run_browser(m, identities, emit):
    default_url = 'http://127.0.0.1:' + os.getenv('PORT', '8000') if os.getenv('SHOPORA_STOREFRONT_DIR') else 'http://frontend'
    url=os.getenv('SHOPORA_BROWSER_URL',default_url)
    with sync_playwright() as p:
        browser=p.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH','/usr/bin/chromium'),headless=True,args=['--no-sandbox','--disable-dev-shm-usage','--no-proxy-server'])
        ctx=browser.new_context(viewport={'width':1440,'height':900}); page=ctx.new_page();page.set_default_timeout(10000)
        # External images are not part of functional testing; avoid third-party network dependency.
        page.route('https://images.unsplash.com/**',lambda r:r.abort())
        def home():
            page.goto(url,wait_until='domcontentloaded',timeout=12000);expect(page.locator('#products article').first).to_be_visible()
        def auth(email,pwd):
            page.get_by_role('button',name='Profile',exact=True).click();page.locator('#email').fill(email);page.locator('#pass').fill(pwd);page.get_by_role('button',name='Sign in',exact=True).click()
        def logout():
            page.get_by_role('button',name='Profile',exact=True).click();page.get_by_role('button',name='Sign out',exact=True).click();expect(page.locator('#products article').first).to_be_visible()
        def search():
            page.locator('#globalSearch').fill('AeroBook Laptop');page.get_by_role('button',name='Search',exact=True).click();expect(page.locator('#products h3').first).to_have_text('AeroBook Laptop')
        def category():
            page.locator('#catbar').get_by_role('button',name='Books',exact=True).click();expect(page.locator('#category')).to_have_value('Books');expect(page.locator('#products .tag').first).to_have_text('Books')
        def detail():
            search();page.locator('#products h3').first.click();expect(page.get_by_role('heading',name='AeroBook Laptop',exact=True)).to_be_visible()
        def guest():
            page.get_by_role('button',name='Cart',exact=True).click();expect(page.locator('#email')).to_be_visible()
        def invalid():
            home();auth('nonexistent@example.invalid','NotARealPassword123!');expect(page.locator('#notice')).to_have_text('Invalid credentials')
        def customer():
            home();auth(*identities['customer']);expect(page.locator('#products article').first).to_be_visible();expect(page.locator('#email')).to_have_count(0)
        def profile():
            page.get_by_role('button', name='Profile', exact=True).click()
            page.get_by_role('button', name='My profile', exact=True).click()
            expect(page.get_by_role('heading', name='Personal information')).to_be_visible()
            expect(page.get_by_role('heading', name='My account')).to_be_visible()
            expect(page.locator('#view')).to_contain_text(identities['customer'][0])
            expect(page.get_by_label('Full name')).to_be_visible()
            home()
        def wishlist():
            search();page.get_by_role('button',name='Save to wishlist').first.click();expect(page.locator('#notice')).to_have_text('Wishlist updated');page.get_by_role('button',name='Wishlist',exact=True).click();expect(page.locator('#view')).to_contain_text('AeroBook Laptop')
        def cart():
            home();search();page.get_by_role('button',name='Add to bag').first.click();expect(page.locator('#notice')).to_have_text('Cart updated');page.get_by_role('button',name='Cart',exact=True).click();expect(page.locator('#view')).to_contain_text('AeroBook Laptop')
        def admin():
            auth(*identities['admin']);expect(page.get_by_role('heading',name='Administration',exact=True)).to_be_visible();page.get_by_role('button',name='QA dashboard',exact=True).click();expect(page.get_by_role('heading',name='Quality assurance',exact=True)).to_be_visible()
        for i,(name,fn) in enumerate(zip(NAMES,[home,search,category,detail,guest,invalid,customer,profile,wishlist,cart,logout,admin]),1):
            tick=time.monotonic(); passed=False
            try:fn();passed=True;actual='Browser assertion passed'
            except Exception as e:actual='Browser assertion failed: '+type(e).__name__+(' (navigation blocked)' if 'ERR_BLOCKED_BY_ADMINISTRATOR' in str(e) else '') # Avoid storing credentials or PII in reports.
            emit({'name':f'PW-{i:02d} · {name}','passed':passed,'expected':name,'actual':actual,'latency_ms':round((time.monotonic()-tick)*1000)})
        ctx.close();browser.close()
