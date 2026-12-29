"""End-to-end checks for 3D Explore in headless Chrome (WebGL via SwiftShader).
Needs the backend on :8000 serving frontend/dist, pointed at the stub LLM (see stub_llm_server.py).

python -I tests/e2e/ui_check_3d.py
"""
import os
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

BASE = "http://127.0.0.1:8002"
SHOTS = Path("/tmp/vidya-3d-shots")
SHOTS.mkdir(exist_ok=True)
CHROME = os.environ.get("CHROME", "/usr/bin/google-chrome")
ARGS = ["--no-sandbox", "--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader"]
results = []


def check(name, fn):
    try:
        fn()
        results.append((name, "PASS", ""))
    except Exception as e:  # noqa: BLE001
        results.append((name, "FAIL", str(e).splitlines()[0][:220]))


def wait_model_loaded(page, timeout=40000):
    page.wait_for_function(
        "() => !!document.querySelector('main [data-viewer=three][data-loaded=true]')",
        timeout=timeout)
    page.wait_for_timeout(1200)


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=CHROME, args=ARGS)
        ctx = browser.new_context(viewport={"width": 1366, "height": 900})
        page = ctx.new_page()
        errors = []
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: errors.append(str(e)))

        def library():
            page.goto(BASE + "/explore3d")
            expect(page.get_by_role("heading", name="3D Explore", exact=True)).to_be_visible()
            expect(page.get_by_role("link", name="3D Explore")).to_be_visible()  # menu link
            expect(page.locator("main li a")).to_have_count(8)
            # Rural-first: the library shows icons, so no 3D file downloads until a model is opened.
            glb = page.evaluate("performance.getEntriesByType('resource').map(r => r.name).filter(n => n.endsWith('.glb'))")
            assert not glb, glb
            page.screenshot(path=SHOTS / "01_library.png", full_page=True)
        check("3D Explore library shows 8 models; menu link present", library)

        def search():
            page.goto(BASE + "/explore3d")
            page.get_by_label("Find a model for your topic").fill("Structure of the atom")
            page.get_by_role("button", name="Find").click()
            expect(page).to_have_url(BASE + "/explore3d/carbon-atom")
            expect(page.get_by_role("heading", name="Carbon atom")).to_be_visible()
            page.goto(BASE + "/explore3d")
            page.get_by_label("Find a model for your topic").fill("rules of cricket")
            page.get_by_role("button", name="Find").click()
            expect(page.get_by_text("There is no 3D model for this topic yet.")).to_be_visible()
        check("Topic search: finds a match, says so honestly when none", search)

        def explore():
            page.goto(BASE + "/explore3d/animal-cell")
            wait_model_loaded(page)
            expect(page.locator("main [data-viewer=three] button.hotspot")).to_have_count(8)
            page.screenshot(path=SHOTS / "02_cell_start.png")
            page.get_by_role("button", name="▶ Start guided tour").click()
            expect(page.get_by_role("heading", name="Cell membrane")).to_be_visible()
            page.get_by_role("button", name="Next part ▶").click()
            expect(page.get_by_role("heading", name="Cytoplasm")).to_be_visible()
            page.locator("main [data-viewer=three] button.hotspot[aria-label^='5:']").click(force=True)
            expect(page.get_by_role("heading", name="Mitochondria (orange)")).to_be_visible()
            page.get_by_role("button", name="Tell me more").click()
            expect(page.get_by_text("cellular respiration")).to_be_visible()
            expect(page.get_by_text("3 of 8 parts explored")).to_be_visible()
            page.wait_for_timeout(1500)
            page.screenshot(path=SHOTS / "03_cell_mitochondria.png")
        check("Model: loads, guided tour, tap hotspot, tell me more, progress", explore)

        def quiz():
            page.goto(BASE + "/explore3d/animal-cell")
            wait_model_loaded(page)
            page.get_by_role("button", name="Nucleus", exact=True).first.click()  # wrong answer to Q1
            expect(page.get_by_text("Not quite.")).to_be_visible()
            page.get_by_role("button", name="Show me on the model").click()
            expect(page.get_by_role("heading", name="Mitochondria (orange)")).to_be_visible()
            page.get_by_role("button", name="Next question").click()
            page.get_by_role("button", name="Nucleus", exact=True).first.click()  # right answer to Q2
            expect(page.get_by_text("Correct!")).to_be_visible()
        check("Did-you-get-it quiz: feedback and 'show me on the model'", quiz)

        def language():
            page.goto(BASE + "/explore3d/dna")
            wait_model_loaded(page)
            page.get_by_label("Language").select_option("kn")
            expect(page.get_by_role("heading", name="[STUB-KN] DNA double helix")).to_be_visible()
            page.get_by_role("button", name="▶ Start guided tour").click()
            expect(page.get_by_text("[STUB-KN] The two sides of the ladder")).to_be_visible()
            expect(page.get_by_text("not yet reviewed by a fluent speaker")).to_be_visible()
            page.reload()  # cached: no second AI call needed
            wait_model_loaded(page)
            page.get_by_label("Language").select_option("kn")
            expect(page.get_by_role("heading", name="[STUB-KN] DNA double helix")).to_be_visible()
            page.get_by_label("Language").select_option("en")
            expect(page.get_by_role("heading", name="DNA double helix", exact=True)).to_be_visible()
        check("Insights in Kannada (AI-translated, labelled, cached), back to English", language)

        def shapes():
            page.goto(BASE + "/explore3d")
            page.get_by_role("tab", name="Shapes lab (maths)").click()
            page.get_by_role("radio", name="Cone").click()
            wait_model_loaded(page)
            expect(page.locator("tr", has_text="Slant height")).to_contain_text("5")
            expect(page.locator("tr", has_text="Volume")).to_contain_text("37.7")
            slider = page.locator("input[type=range]").first
            slider.fill("6")
            expect(page.locator("tr", has_text="Volume")).to_contain_text("150.8")  # (1/3)·π·6²·4
            page.wait_for_timeout(1500)
            page.screenshot(path=SHOTS / "04_shapes_lab.png")
        check("Shapes lab: cone measurements exact and update with the slider", shapes)

        def lesson_link():
            page.goto(BASE + "/lesson")
            page.get_by_label("Subject").fill("Biology")
            page.get_by_label("Topic").fill("Animal cell")
            page.get_by_role("checkbox", name="Bilingual lesson — second language").uncheck()
            page.get_by_role("button", name="Generate lesson").click()
            expect(page.get_by_role("link", name="See it in 3D: Animal cell")).to_be_visible()
            page.get_by_role("link", name="See it in 3D: Animal cell").click()
            expect(page).to_have_url(BASE + "/explore3d/animal-cell")
        check("Lesson shows 'See it in 3D' when a model matches", lesson_link)

        def dashboards():
            page.goto(BASE + "/student")
            expect(page.get_by_role("link", name="See it in 3D Turn and tap 3D models of cells, atoms, DNA and more")).to_be_visible()
            page.goto(BASE + "/teacher")
            expect(page.get_by_role("link", name="3D Explore Show a topic as an interactive 3D model")).to_be_visible()
        check("Dashboards link to 3D Explore", dashboards)

        def offline():
            page.goto(BASE + "/explore3d/earth-layers")
            wait_model_loaded(page)
            page.wait_for_function("navigator.serviceWorker && navigator.serviceWorker.controller !== null", timeout=15000)
            page.goto(BASE + "/explore3d/earth-layers")
            wait_model_loaded(page)
            ctx.set_offline(True)
            page.reload()
            wait_model_loaded(page)
            page.get_by_role("button", name="▶ Start guided tour").click()
            expect(page.get_by_role("heading", name="Crust")).to_be_visible()
            page.screenshot(path=SHOTS / "05_offline_earth.png")
            ctx.set_offline(False)
        check("A model viewed once opens again offline", offline)

        def mobile():
            m = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
            mp = m.new_page()
            mp.goto(BASE + "/explore3d/plant-cell")
            wait_model_loaded(mp)
            mp.get_by_role("button", name="▶ Start guided tour").click()
            mp.wait_for_timeout(1500)
            mp.screenshot(path=SHOTS / "06_mobile_plant.png", full_page=True)
            width = mp.evaluate("document.documentElement.scrollWidth")
            assert width <= 392, f"horizontal overflow on mobile: {width}px"
            m.close()
        check("Mobile: model page works, no horizontal overflow", mobile)

        def shapes_not_cached():  # regression for F2
            page.goto(BASE + "/explore3d")
            page.wait_for_function("navigator.serviceWorker && navigator.serviceWorker.controller !== null", timeout=15000)
            page.reload()
            page.get_by_role("tab", name="Shapes lab (maths)").click()
            page.get_by_role("radio", name="Cone").click()
            s = page.locator("input[type=range]").first
            for v in ["2", "3", "4", "5"]:
                s.fill(v)
                page.wait_for_timeout(600)
            keys = page.evaluate("async () => { const o = []; for (const n of await caches.keys()) { const c = await caches.open(n); for (const r of await c.keys()) o.push(r.url) } return o }")
            assert not [k for k in keys if "/solids/" in k], "Shapes-lab files must not fill the offline cache"
            assert any("/api/models3d" in k for k in keys), "3D catalogue should still be cached"
        check("Offline cache keeps 3D data but not every Shapes-lab size", shapes_not_cached)

        def language_race():  # regression for F6
            import json as _json
            pg = ctx.new_page()

            def slow_kn(route):
                body = _json.loads(route.request.post_data or "{}")
                if body.get("language") == "kn":
                    pg.wait_for_timeout(2500)
                    route.fulfill(json={"language": "kn", "text": {"title": "KNX", "summary": "s", "note": None, "hotspots": [
                        {"id": h, "label": "K", "insight": "K", "more": None} for h in ["backbone", "at", "gc", "turn", "strands", "code"]],
                        "questions": [{"question": "K", "options": ["a", "b", "c"]}] * 3},
                        "meta": {"provider": "x", "model": "x", "language_status": {}, "warnings": []}})
                else:
                    route.continue_()
            pg.evaluate("() => 0")
            pg.route("**/api/models3d/dna/translate", slow_kn)
            pg.goto(BASE + "/explore3d/dna")
            pg.evaluate("() => { for (const k of Object.keys(localStorage)) if (k.startsWith('vidya.3d.dna')) localStorage.removeItem(k) }")
            pg.reload()
            pg.wait_for_selector("h1")
            pg.get_by_label("Language").select_option("kn")
            pg.wait_for_timeout(300)
            pg.get_by_label("Language").select_option("en")
            pg.wait_for_timeout(4000)
            assert pg.locator("h1").inner_text() == "DNA double helix", pg.locator("h1").inner_text()
            pg.close()
        check("Late reply for an earlier language does not overwrite the current one", language_race)

        def main_bundle_small():
            page.goto(BASE + "/")
            loaded = page.evaluate("performance.getEntriesByType('resource').map(r => r.name).filter(n => n.includes('model-viewer') || n.includes('three.module'))")
            assert not loaded, f"3D libraries should not load on the home page: {loaded}"
        check("3D libraries (Three.js, model-viewer) are not loaded on other pages", main_bundle_small)

        def threejs_viewer_controls():
            page.goto(BASE + "/explore3d/water-molecule")
            wait_model_loaded(page)
            loaded = page.evaluate("performance.getEntriesByType('resource').map(r => r.name).filter(n => n.includes('three.module'))")
            assert loaded, "the Three.js chunk should load on a model page"
            canvas = page.locator("main [data-viewer=three] canvas")
            expect(canvas).to_have_count(1)
            before = page.locator("main [data-viewer=three] button.hotspot").first.evaluate("e => e.style.transform")
            box = canvas.bounding_box()
            # Start the drag away from the centre, where a hotspot button may sit on top of the canvas.
            x0, y0 = box["x"] + box["width"] * 0.2, box["y"] + box["height"] * 0.8
            page.mouse.move(x0, y0)
            page.mouse.down()
            page.mouse.move(x0 + 200, y0 - 40, steps=10)
            page.mouse.up()
            page.wait_for_timeout(600)
            after = page.locator("main [data-viewer=three] button.hotspot").first.evaluate("e => e.style.transform")
            assert before != after, "dragging should turn the model (hotspots move)"
            page.get_by_role("img", name="3D model: Water molecule", exact=False).focus()
            page.keyboard.press("ArrowLeft")
            page.get_by_role("button", name="Reset view").click()
            page.screenshot(path=SHOTS / "09_threejs_water.png")
        check("Three.js viewer: loads, drag and keyboard turn the model, reset", threejs_viewer_controls)

        def classic_fallback():
            page.goto(BASE + "/explore3d/methane")
            wait_model_loaded(page)
            page.get_by_role("radio", name="Classic viewer with AR").click()
            page.wait_for_function("() => { const v = document.querySelector('main model-viewer[camera-controls]'); return v && v.loaded; }", timeout=40000)
            expect(page.locator("main model-viewer button.hotspot")).to_have_count(5)
            page.get_by_role("radio", name="Three.js viewer").click()
            wait_model_loaded(page)
        check("Classic viewer (model-viewer with AR) still works as a fallback", classic_fallback)

        def challenges():
            page.goto(BASE + "/explore3d/animal-cell")
            wait_model_loaded(page)
            panel = page.get_by_label("3D challenges")
            panel.get_by_role("button", name="Start discover").click()
            # Discover: tap the asked-for part on the model, for every prompt
            for _ in range(8):
                current = panel.locator("li.bg-marigold-50 strong")
                if not current.count():
                    break
                prompt = current.first.inner_text()
                page.locator("main [role=list] button").filter(has_text=prompt).first.click()
                expect(panel.get_by_text(f"you chose {prompt}", exact=False)).to_be_visible()
            panel.get_by_role("button", name="Check my answers").click()
            expect(panel.get_by_text("5 of 5 correct")).to_be_visible()
            page.screenshot(path=SHOTS / "10_challenge_discover.png")
            panel.get_by_role("tab", name="Match").click()
            panel.get_by_role("button", name="Start match").click()
            for sel in panel.locator("select").all():
                sel.select_option(index=1)
            panel.get_by_role("button", name="Check my answers").click()
            expect(panel.get_by_text("correct", exact=False).first).to_be_visible()
            panel.get_by_role("tab", name="Challenge").click()
            panel.get_by_role("button", name="Start challenge").click()
            for fs in panel.locator("fieldset").all():
                fs.locator("input[type=radio]").first.check()
            panel.get_by_role("button", name="Check my answers").click()
            expect(panel.get_by_text("correct", exact=False).first).to_be_visible()
        check("Challenges: discover by tapping parts, match, quiz, checked by the server", challenges)

        relevant = [e for e in errors if "fonts.g" not in e and "ERR_INTERNET_DISCONNECTED" not in e
                    and "Failed to load resource" not in e]
        results.append(("No unexpected browser console errors", "PASS" if not relevant else "FAIL", "; ".join(relevant[:3])))
        browser.close()

    w = max(len(r[0]) for r in results)
    for name, status, msg in results:
        print(f"{status:4}  {name.ljust(w)}  {msg}")
    print(f"\n{sum(r[1] == 'PASS' for r in results)}/{len(results)} passed")


if __name__ == "__main__":
    main()
