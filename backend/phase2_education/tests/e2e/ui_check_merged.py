"""Browser checks for the merged STEM Lab and the teacher and student accounts (headless Chrome, Playwright).
Needs the backend on :8000 serving frontend/dist, pointed at the stub LLM, with a fresh ACCOUNTS_DB.

python -I tests/e2e/ui_check_merged.py
"""
import os
import time
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

BASE = "http://127.0.0.1:8002"
SHOTS = Path("/tmp/vidya-shots")
SHOTS.mkdir(exist_ok=True)
CHROME = os.environ.get("CHROME", "/usr/bin/google-chrome")
results = []
SUFFIX = str(int(time.time()))[-6:]


def check(name, fn):
    try:
        fn()
        results.append((name, "PASS", ""))
    except Exception as e:  # noqa: BLE001
        results.append((name, "FAIL", str(e).splitlines()[0][:220]))


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=CHROME, args=["--no-sandbox"])
        teacher = browser.new_context(viewport={"width": 1366, "height": 900})
        student = browser.new_context(viewport={"width": 1366, "height": 900})
        tp, sp = teacher.new_page(), student.new_page()
        errors = []
        for pg in (tp, sp):
            pg.on("pageerror", lambda e: errors.append(str(e)))
            # Only errors from this app count; the sandbox blocks some outside resources (fonts), which is not an app fault.
            pg.on("console", lambda m: errors.append(m.text) if m.type == "error" and "status of 401" not in m.text and "status of 422" not in m.text
                  and m.location.get("url", "").startswith(BASE) else None)
        state = {}

        def signup(page, role, username):
            page.goto(BASE + "/account")
            page.get_by_role("tab", name="Create account").click()
            page.get_by_label("Teacher" if role == "teacher" else "Student", exact=True).check()
            page.get_by_label("Your name").fill(username.split("_")[0].title())
            page.get_by_label("Username").fill(username)
            page.get_by_label("Password").fill("password123")
            page.get_by_role("button", name="Create account").click()

        def teacher_signup_and_class():
            signup(tp, "teacher", f"teacher_{SUFFIX}")
            expect(tp.get_by_role("heading", name="My classes", exact=True)).to_be_visible()
            tp.get_by_label("New class name").fill("Class 6 A Science")
            tp.get_by_role("button", name="Create class").click()
            code = tp.locator("span.font-mono").first
            expect(code).to_have_text(__import__("re").compile(r"^[A-Z0-9]{6}$"))
            state["code"] = code.inner_text()
            tp.screenshot(path=SHOTS / "m01_teacher_classes.png", full_page=True)
        check("Teacher signs up and creates a class with a code", teacher_signup_and_class)

        def student_signup_and_join():
            signup(sp, "student", f"student_{SUFFIX}")
            expect(sp.get_by_role("heading", name="What do you want to learn today?")).to_be_visible()
            sp.get_by_label("Class code from your teacher").fill(state["code"])
            sp.get_by_role("button", name="Join class").click()
            expect(sp.get_by_text("Class 6 A Science")).to_be_visible()
        check("Student signs up and joins with the code", student_signup_and_join)

        def village():
            sp.goto(BASE + "/village")
            expect(sp.get_by_role("heading", name="Science in my village")).to_be_visible()
            sp.get_by_role("tab", name="Rainwater harvesting").click()
            expect(sp.get_by_text("6000 litres")).to_be_visible()
            sp.get_by_label("Roof area").fill("200")
            expect(sp.get_by_text("12000 litres")).to_be_visible()
            sp.get_by_label("Collection efficiency", exact=False).first.focus()
            sp.locator("input[name='chk-Rainwater harvesting']").first.check()
            sp.get_by_role("button", name="Check answer").click()
            expect(sp.get_by_text("Correct").or_(sp.get_by_text("Not quite")).first).to_be_visible()
            sp.screenshot(path=SHOTS / "m02_village.png", full_page=True)
        check("Village science: calculator updates and check question records", village)

        def stem_topic_translate_practice():
            sp.goto(BASE + "/stem")
            sp.get_by_role("link", name="Gravity").click()
            expect(sp.get_by_role("heading", name="Gravity")).to_be_visible()
            sp.get_by_role("tab", name="Innovator (Classes 11 and 12)").click()
            expect(sp.get_by_text("Kepler", exact=False)).to_be_visible()
            expect(sp.get_by_role("heading", name="In your NCERT textbook")).to_be_visible()
            expect(sp.get_by_text("Exploring Forces", exact=False)).to_be_visible()
            sp.get_by_label("Read this in").select_option("kn")
            sp.get_by_role("button", name="Translate", exact=True).click()
            expect(sp.get_by_text("[STUB translation]", exact=False)).to_be_visible()
            sp.screenshot(path=SHOTS / "m03_stem_topic.png", full_page=True)
            sp.get_by_role("tab", name="Practice").click()
            expect(sp.get_by_role("button", name="Check").first).to_be_visible()
            for i in range(5):
                q = sp.locator("div.rounded-xl.border").filter(has=sp.get_by_role("button", name="Check")).first
                if q.locator("input[type=radio]").count():
                    q.locator("input[type=radio]").first.check()
                else:
                    q.locator("input").first.fill("1")
                q.get_by_role("button", name="Check").click()
                expect(sp.get_by_role("button", name="Check")).to_have_count(4 - i)
            expect(sp.get_by_text("Score:", exact=False)).to_be_visible()
        check("STEM topic: levels, AI translation, practice questions graded", stem_topic_translate_practice)

        def simulation():
            sp.goto(BASE + "/sims/projectile")
            expect(sp.get_by_role("img", name="Graph of Height (m) against Horizontal distance (m)")).to_be_visible()
            before = sp.get_by_text("Range").locator("xpath=following-sibling::dd").inner_text()
            sp.get_by_label("Launch angle", exact=False).fill("30")
            expect(sp.get_by_text("Range").locator("xpath=following-sibling::dd")).not_to_have_text(before)
            sp.screenshot(path=SHOTS / "m04_simulation.png", full_page=True)
            sp.goto(BASE + "/sims/refraction")
            expect(sp.get_by_role("img", name="Light ray diagram")).to_be_visible()
        check("Simulations: chart redraws when a slider moves; ray diagram", simulation)

        def chemlab():
            sp.goto(BASE + "/chemlab")
            sp.get_by_label("Equation (use -> or =)").fill("Fe + O2 -> Fe2O3")
            sp.get_by_role("button", name="Balance").click()
            expect(sp.get_by_text("4 Fe + 3 O₂ → 2 Fe₂O₃")).to_be_visible()
            sp.get_by_label("Equation (use -> or =)").fill("H2 + O2")
            sp.get_by_role("button", name="Balance").click()
            expect(sp.get_by_role("alert")).to_contain_text("'='")
            sp.get_by_role("tab", name="Periodic table").click()
            sp.get_by_role("button", name="Sodium, atomic number 11").click()
            expect(sp.get_by_text("Sodium (Na)")).to_be_visible()
            sp.get_by_role("tab", name="Formula solver").click()
            sp.get_by_role("button", name="Solve").click()
            expect(sp.get_by_text("F = 20", exact=False)).to_be_visible()
            sp.screenshot(path=SHOTS / "m05_chemlab.png", full_page=True)
        check("Chemistry tools: balancer, error message, periodic table, solver", chemlab)

        def teacher_sees_progress():
            tp.goto(BASE + "/classes")
            row = tp.get_by_role("row").filter(has_text=f"student_{SUFFIX}")
            expect(row).to_be_visible()
            expect(row).not_to_contain_text("–\t–")
            cells = row.locator("td").all_inner_texts()
            assert int(cells[2]) >= 2, cells
            tp.screenshot(path=SHOTS / "m06_teacher_progress.png", full_page=True)
        check("Teacher sees the student's activities and score", teacher_sees_progress)

        def student_cannot_open_teacher_view():
            sp.goto(BASE + "/classes")
            expect(sp.get_by_text("Log in as a teacher")).to_be_visible()
        check("Student cannot see the teacher view", student_cannot_open_teacher_view)

        def logout_login():
            sp.goto(BASE + "/account")
            sp.get_by_role("button", name="Log out").click()
            expect(sp.get_by_role("tab", name="Log in")).to_be_visible()
            sp.get_by_label("Username").fill(f"student_{SUFFIX}")
            sp.get_by_label("Password").fill("wrong-password")
            sp.get_by_role("button", name="Log in").click()
            expect(sp.get_by_role("alert")).to_contain_text("Wrong username or password")
            sp.get_by_label("Password").fill("password123")
            sp.get_by_role("button", name="Log in").click()
            expect(sp.get_by_text("Hello,", exact=False)).to_be_visible()
        check("Log out, wrong password message, log back in", logout_login)

        def mobile():
            m = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True)
            pg = m.new_page()
            pg.goto(BASE + "/village")
            expect(pg.get_by_role("heading", name="Science in my village")).to_be_visible()
            w = pg.evaluate("document.documentElement.scrollWidth")
            assert w <= 392, f"page is {w}px wide on a 390px phone"
            pg.screenshot(path=SHOTS / "m07_mobile_village.png", full_page=True)
            m.close()
        check("Phone-sized screen: no sideways scrolling", mobile)

        def no_errors():
            real = [e for e in errors if "favicon" not in e]
            assert not real, real[:3]
        check("No JavaScript errors", no_errors)
        browser.close()

    w = max(len(n) for n, _, _ in results)
    for n, s, d in results:
        print(f"{s}  {n.ljust(w)}  {d}")
    print(f"\n{sum(s == 'PASS' for _, s, _ in results)}/{len(results)} passed")


if __name__ == "__main__":
    main()
