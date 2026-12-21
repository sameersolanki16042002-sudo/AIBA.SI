"""Run only against your own deployment. Uses AIBA_URL and AIBA_TOKEN in environment."""
import os
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright
url=os.environ['AIBA_URL'].rstrip('/')
origin=urlsplit(url)
if origin.scheme!='https' or origin.path or origin.username or origin.query or origin.fragment:raise ValueError('Use bare HTTPS origin')
with sync_playwright() as pw:
    browser=pw.chromium.launch()
    for w,h in [(360,800),(390,844),(1440,900)]:
        page=browser.new_page(viewport={'width':w,'height':h},is_mobile=w<500,has_touch=w<500)
        errors=[]
        page.on('pageerror',lambda error:errors.append(str(error)))
        page.goto(url,timeout=120000)
        assert page.evaluate('location.origin')==url
        assert 'v0.10' in page.locator('.sidefoot').text_content()
        page.evaluate("t=>{token=t;sessionStorage.setItem('aibaToken',t)}",os.environ['AIBA_TOKEN'])
        page.get_by_text('Check this screen',exact=True).click()
        page.click('#update-data')
        page.wait_for_selector('#update-details:not(.hidden)',timeout=120000)
        page.fill('#query','RELIANCE.NS');page.click('#send')
        page.wait_for_selector('.company-report',timeout=180000)
        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
        assert page.locator('.dcf').is_visible() and page.locator('.ticks').is_visible()
        assert not errors,errors
        print('Layout and report rendered',w,h,page.locator('#update-status').inner_text())
        page.close()
    browser.close()
