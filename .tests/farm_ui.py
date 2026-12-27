"""Offline Playwright test. Run python3 .tests/farm_ui.py with Chromium installed."""

import json
import shutil
from pathlib import Path
from urllib.parse import unquote, urlsplit
from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
URL = "https://xoxy123.github.io/studywarts-dashboard/"
FARM = "https://shredbound-dashboard.gabriel-erikss137086.chatgpt.site/farm/?company=studywarts"
# The page exercises its real sign-in, tab and subscription paths on test data.
SUPABASE = """
window.views=0;
window.supabase={createClient:(_url,_key,options)=>({
  rpc:async()=>({data:options.global.headers['x-dash-code']==='fixture'}),
  from:table=>({select:()=>({
    eq:()=>({maybeSingle:()=>({data:null})}),
    data:table==='dash_tiktok_stats' ? [
      {taken_on:'2026-12-18',window_days:7,views:window.views,author:'private',note:'private'},
      {taken_on:'2026-12-11',window_days:7,views:102}
    ] : []
  })}),
  channel:()=>({on(_t,_o,update){window.trigger=()=>update({table:'dash_tiktok_stats'});return this},
                subscribe(){}})
})};
"""
EMBED = """<textarea></textarea><output></output><script>
  addEventListener('message',e=>{
    if(e.data.type==='farm-metrics')document.querySelector('output').textContent=JSON.stringify(e.data.data);
  })
</script>"""
loads = []
errors = []


def serve(route):
    req = route.request
    if req.url == URL:
        return route.fulfill(path=ROOT / "index.html")
    if req.url.startswith("https://cdn.jsdelivr.net/npm/@supabase/"):
        return route.fulfill(content_type="text/javascript", body=SUPABASE)
    if req.url.startswith(FARM):
        loads.append(req.url)
        assert "referer" not in req.headers
        return route.fulfill(content_type="text/html", body=EMBED)
    if req.url.startswith("https://fonts.googleapis.com/"):
        return route.fulfill(content_type="text/css", body="")
    return route.abort()


with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=shutil.which("chromium"), chromium_sandbox=True)
    page = browser.new_page(viewport={"width":390,"height":844}, reduced_motion="reduce")
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.route("**/*", serve)
    page.goto(URL + "#farm")
    expect(page.locator("#gate")).to_be_visible()
    expect(page.locator("#p-farm iframe")).to_have_count(0)
    assert not loads
    page.locator("#g-name").fill("Test")
    page.locator("#g-code").fill("fixture")
    page.locator("#gate-form button").click()
    frame = page.locator("#p-farm iframe")
    expect(frame).to_be_visible()
    expect(page.locator("#intro")).to_be_hidden()
    assert frame.bounding_box()["width"] <= 390
    initial = unquote(urlsplit(frame.get_attribute("src")).fragment.removeprefix("metrics="))
    assert not any(value in initial for value in ["private", "fixture", "Test"])
    snap = json.loads(initial)
    assert snap["company"] == "studywarts"
    assert (snap["social"][0]["value"], snap["social"][0]["previous"]) == (0, 102)
    chat = page.frame_locator("#p-farm iframe")
    chat.locator("textarea").fill("Utkast")
    page.evaluate("window.views=125; window.trigger()")
    expect(chat.locator("output")).to_contain_text('"value":125')
    expect(chat.locator("textarea")).to_have_value("Utkast")
    assert "private" not in chat.locator("output").text_content()
    assert len(loads) == 1
    page.locator("[data-tab=feedback]").click()
    expect(frame).to_have_count(0)
    expect(page.locator("#quote")).to_be_visible()
    page.locator("[data-tab=farm]").click()
    expect(frame).to_be_visible()
    assert not errors,errors
    browser.close()
    print("Farm login gate, mobile layout, aggregate totals, live updates and tab transitions passed")
