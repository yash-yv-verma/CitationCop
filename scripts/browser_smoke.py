"""Real-browser smoke test. Requires pip install '.[dev]' and a Chromium installation.
Runs an isolated local server and terminates it afterward. No live API calls.
"""
from __future__ import annotations
import argparse,json,os,shutil,subprocess,sys,tempfile,time,urllib.request
from pathlib import Path
from playwright.sync_api import sync_playwright,expect


def main():
    p=argparse.ArgumentParser();p.add_argument('--output-dir',default='artifacts/browser');p.add_argument('--chromium');p.add_argument('--port',type=int,default=8765);a=p.parse_args()
    root=Path(__file__).resolve().parents[1];out=Path(a.output_dir).resolve();out.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='citationcop_browser_') as data:
        env={**os.environ,'CITATIONCOP_DATA_DIR':data,'LLM_ENABLED':'false','ENABLE_EXTERNAL_SEARCH':'false'}
        with (out/'server.log').open('w') as log:
            proc=subprocess.Popen([sys.executable,'-m','citationcop','--port',str(a.port)],cwd=root,env=env,stdout=log,stderr=log)
            try:
                url=f'http://127.0.0.1:{a.port}'
                for _ in range(80):
                    try:
                        urllib.request.urlopen(url+'/api/health',timeout=1);break
                    except Exception:time.sleep(.1)
                errors=[]
                with sync_playwright() as pw:
                    executable=a.chromium or shutil.which('chromium') or shutil.which('google-chrome')
                    browser=pw.chromium.launch(headless=True,**({'executable_path':executable} if executable else {}),args=['--no-sandbox'])
                    page=browser.new_page(viewport={'width':1440,'height':1000},device_scale_factor=1)
                    page.on('pageerror',lambda err:errors.append(str(err)))
                    page.goto(url);expect(page.get_by_role('heading',name='A clearer view of your citations.')).to_be_visible()
                    page.screenshot(path=str(out/'01_home.png'),full_page=True)
                    page.get_by_role('button',name='Explore the working demo').click()
                    expect(page.get_by_text('Offline literal screen.',exact=False)).to_be_visible(timeout=20000)
                    page.screenshot(path=str(out/'02_audit.png'),full_page=True)
                    page.locator('[data-action="filter"][data-id="uncited"]').click()
                    page.get_by_role('button',name='Find supporting source').click()
                    expect(page.get_by_role('heading',name='Source recommendation checks')).to_be_visible(timeout=10000)
                    page.screenshot(path=str(out/'03_recommendation.png'),full_page=True)
                    page.locator('[data-view="repairs"]').click()
                    for _ in range(6):
                        buttons=page.locator('[data-action="decision"][data-status="accepted"]:not([disabled])')
                        if not buttons.count():break
                        buttons.first.click();page.wait_for_timeout(150)
                    expect(page.get_by_text('3 accepted repairs will be applied to exports.',exact=False)).to_be_visible()
                    page.screenshot(path=str(out/'04_repairs.png'),full_page=True)
                    with page.expect_download() as download:
                        page.get_by_role('button',name='Export bundle',exact=True).click()
                    download.value.save_as(str(out/'browser_export.zip'))
                    page.get_by_role('button',name='Preview reviewed manuscript').click()
                    expect(page.get_by_text('BeaconNet improves calibration [10].',exact=False)).to_be_visible()
                    page.screenshot(path=str(out/'05_preview.png'),full_page=True)
                    page.get_by_role('button',name='Close dialog').click()
                    page.locator('[data-view="sources"]').click()
                    page.locator('#search-query').fill('BeaconNet improves calibration')
                    page.locator('#search-form button[type="submit"]').click()
                    expect(page.locator('#search-results .source-card').first).to_be_visible()
                    page.screenshot(path=str(out/'06_sources.png'),full_page=True)
                    page.locator('[data-view="runs"]').click()
                    expect(page.get_by_role('heading',name='Compare runs, not impressions.')).to_be_visible()
                    page.screenshot(path=str(out/'07_runs.png'),full_page=True)
                    page.locator('[data-view="settings"]').click()
                    expect(page.get_by_role('heading',name='Your tools. Your limits.')).to_be_visible()
                    page.screenshot(path=str(out/'08_settings.png'),full_page=True)
                    page.locator('[data-view="repairs"]').click()
                    page.get_by_role('button',name='Create reviewed copy & re-audit').click()
                    expect(page.get_by_role('heading',name='AtlasNet / demonstration - reviewed')).to_be_visible()
                    page.get_by_role('button',name='Run citation audit',exact=True).click()
                    page.locator('#run-form button[type="submit"]').click()
                    expect(page.get_by_text('Offline literal screen.',exact=False)).to_be_visible(timeout=10000)
                    page.screenshot(path=str(out/'09_reaudited.png'),full_page=True)
                    page.set_viewport_size({'width':390,'height':844})
                    page.screenshot(path=str(out/'10_mobile.png'),full_page=True)
                    overflow=page.evaluate('document.documentElement.scrollWidth > window.innerWidth + 1')
                    assert not overflow,'Mobile page has horizontal overflow'
                    assert not errors,errors
                    browser.close()
                (out/'browser_results.json').write_text(json.dumps({'passed':True,'javascript_errors':errors,'checks':['home','demo audit','recommendation','accept three repairs','ZIP download','preview','local search','history','settings','reviewed fork','reaudit','mobile overflow']},indent=2))
                print('Browser smoke passed; screenshots in',out)
            finally:
                proc.terminate()
                try:proc.wait(timeout=10)
                except subprocess.TimeoutExpired:proc.kill()
if __name__=='__main__':main()
