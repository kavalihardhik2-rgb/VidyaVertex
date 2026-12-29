"""End-to-end UI walkthrough in headless Chrome (Playwright). Needs the backend on :8000 serving frontend/dist,
pointed at the stub LLM (see stub_llm_server.py). Writes screenshots to /tmp/vidya-shots.

python -I tests/e2e/ui_check.py
"""
import os
import sys
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import app  # noqa: E402,F401  (puts backend/shared on the path)
from tests.test_documents import make_docx, make_scanned_pdf, make_text_pdf  # noqa: E402

BASE = "http://127.0.0.1:8002"
SHOTS = Path("/tmp/vidya-shots")
SHOTS.mkdir(exist_ok=True)
CHROME = os.environ.get("CHROME", "/usr/bin/google-chrome")
results = []


def check(name, fn):
    try:
        fn()
        results.append((name, "PASS", ""))
    except Exception as e:  # noqa: BLE001
        results.append((name, "FAIL", str(e).splitlines()[0][:200]))


def main():
    tmp = Path("/tmp/vidya-files")
    tmp.mkdir(exist_ok=True)
    (tmp / "science.pdf").write_bytes(make_text_pdf())
    (tmp / "chem.docx").write_bytes(make_docx())
    (tmp / "scan.pdf").write_bytes(make_scanned_pdf())

    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=CHROME, args=["--no-sandbox"])
        ctx = browser.new_context(viewport={"width": 1366, "height": 900})
        page = ctx.new_page()
        errors = []
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: errors.append(str(e)))

        def home():
            page.goto(BASE + "/")
            expect(page.get_by_role("heading", name="Teach and learn in the language that makes sense")).to_be_visible()
            expect(page.get_by_text("ಕನ್ನಡ").first).to_be_visible()
            page.screenshot(path=SHOTS / "01_home.png", full_page=True)
        check("Home page loads with language status", home)

        def translate():
            page.goto(BASE + "/translate")
            page.get_by_label("Text to translate").fill("Water boils at 100 degrees Celsius.")
            page.get_by_label("To", exact=True).select_option("kn")
            page.get_by_role("button", name="Translate", exact=True).click()
            out = page.locator("textarea[lang='kn-IN']")
            expect(out).to_have_value("[STUB translation] Water boils at 100 degrees Celsius.")
            out.fill("corrected by teacher")
            page.get_by_role("button", name="⚑ Flag as inaccurate").click()
            expect(page.get_by_role("button", name="Flagged ✓")).to_be_visible()
            page.get_by_role("button", name="Save", exact=True).click()
            expect(page.get_by_role("button", name="Saved ✓")).to_be_visible()
            page.screenshot(path=SHOTS / "02_translate.png", full_page=True)
        check("Text translation, edit, flag, save", translate)

        def stale_target():  # regression for F1 in docs/BUG_AUDIT_REPORT.md
            page.goto(BASE + "/translate")
            page.get_by_label("Text to translate").fill("Water boils at 100 degrees Celsius.")
            page.get_by_label("To", exact=True).select_option("kn")
            page.get_by_role("button", name="Translate", exact=True).click()
            page.wait_for_selector("textarea[lang='kn-IN']")
            page.get_by_label("To", exact=True).select_option("hi")
            expect(page.get_by_text("This is the Kannada translation of your earlier text")).to_be_visible()
            assert page.locator("textarea[lang='kn-IN']").count() == 1, "output must stay marked as Kannada"
        check("Translator keeps the output's language after the target changes", stale_target)

        def untested_disabled():
            page.goto(BASE + "/translate")
            opt = page.locator("select").nth(1).locator("option[value='ta']")
            assert opt.is_disabled(), "Tamil should be disabled until untested languages are allowed"
        check("Untested language (Tamil) disabled by default", untested_disabled)

        def voice_tab():
            page.goto(BASE + "/translate")
            page.get_by_role("tab", name="Voice translation").click()
            expect(page.get_by_text("does not record or store audio")).to_be_visible()
            page.get_by_label("Recognised text").fill("Good morning class")
            page.get_by_role("button", name="Translate", exact=True).click()
            expect(page.get_by_text("[STUB translation] Good morning class")).to_be_visible()
            expect(page.get_by_text("Measured translation time")).to_be_visible()
            page.screenshot(path=SHOTS / "03_voice.png", full_page=True)
        check("Voice tab: typed transcript translates, latency shown", voice_tab)

        def voice_unsupported():  # phase 8: a browser without speech recognition must still translate typed text
            c2 = browser.new_context()
            c2.add_init_script("delete window.SpeechRecognition; delete window.webkitSpeechRecognition;")
            pg = c2.new_page()
            pg.goto(BASE + "/translate")
            pg.get_by_role("tab", name="Voice translation").click()
            expect(pg.get_by_text("Speech recognition unavailable in this browser")).to_be_visible()
            expect(pg.get_by_role("button", name="Start speaking")).to_be_disabled()
            pg.get_by_label("Recognised text").fill("Open your books")
            pg.get_by_role("button", name="Translate", exact=True).click()
            expect(pg.get_by_text("[STUB translation] Open your books")).to_be_visible()
            pg.get_by_role("tab", name="Text translation").click()
            pg.get_by_label("Text to translate").fill("Hello class")
            pg.get_by_role("button", name="Translate", exact=True).click()
            expect(pg.locator("textarea[lang='hi-IN']")).to_have_value("[STUB translation] Hello class")
            c2.close()
        check("No speech recognition: voice tab explains, typed translation still works", voice_unsupported)

        def lesson():
            page.goto(BASE + "/lesson")
            page.get_by_label("Subject").fill("Math")
            page.get_by_role("option", name="Mathematics", exact=True).click()
            page.get_by_label("Topic").click()
            page.get_by_role("option", name="Fractions").click()
            page.get_by_label("Class / Grade").select_option("5")
            page.get_by_role("button", name="Generate lesson").click()
            expect(page.get_by_role("heading", name="[STUB] Lesson: Fractions", exact=True)).to_be_visible()
            expect(page.get_by_role("heading", name="[STUB translated] [STUB] Lesson: Fractions", exact=True)).to_be_visible()
            page.get_by_role("button", name="✎ Edit").first.click()
            page.get_by_label("Title").first.fill("Fractions – edited by teacher")
            page.get_by_role("button", name="Done editing").click()
            expect(page.get_by_role("heading", name="Fractions – edited by teacher", exact=True)).to_be_visible()
            expect(page.get_by_text("no longer matches")).to_be_visible()
            page.get_by_role("button", name="Save", exact=True).click()
            expect(page.get_by_role("button", name="Saved ✓")).to_be_visible()
            page.screenshot(path=SHOTS / "04_lesson.png", full_page=True)
        check("Bilingual lesson: preset subject, generate, edit, save", lesson)

        def custom_subject():
            page.goto(BASE + "/lesson")
            page.get_by_label("Subject").fill("Indian Classical Music")
            page.get_by_label("Topic").fill("Introduction to Ragas")
            page.get_by_role("checkbox", name="Bilingual lesson — second language").uncheck()
            page.get_by_role("button", name="Generate lesson").click()
            expect(page.get_by_role("heading", name="[STUB] Lesson: Introduction to Ragas", exact=True)).to_be_visible()
        check("Custom subject and topic lesson", custom_subject)

        def worksheet():
            page.goto(BASE + "/worksheet")
            page.get_by_label("Subject").fill("Physics")
            page.get_by_label("Topic").fill("Motion")
            page.get_by_role("button", name="Generate worksheet").click()
            expect(page.get_by_text("[stub MCQ]")).to_be_visible()
            assert page.get_by_text("Answer:").count() == 0, "answer key must not show on student sheet"
            page.get_by_role("tab", name="Answer key (teacher)").click()
            expect(page.get_by_text("Answer:").first).to_be_visible()
            page.get_by_role("button", name="Save", exact=True).click()
            expect(page.get_by_role("button", name="Saved ✓")).to_be_visible()
            page.screenshot(path=SHOTS / "05_worksheet.png", full_page=True)
        check("Worksheet: student sheet separate from answer key", worksheet)

        def quiz():
            page.goto(BASE + "/quiz")
            page.get_by_label("Subject").fill("Biology")
            page.get_by_label("Topic").fill("Human Body")
            page.get_by_role("button", name="Start quiz").click()
            expect(page.get_by_text("[stub Q0]")).to_be_visible()
            for i, choose in enumerate([0, 3, 2]):  # correct indexes are 0,1,2 -> two correct
                page.get_by_role("radio").nth(choose).click()
                expect(page.get_by_text(f"[stub explanation {i}]").first).to_be_visible()
                page.get_by_role("button", name="Next question →" if i < 2 else "See results").click()
            expect(page.get_by_text("2 / 3")).to_be_visible()
            expect(page.get_by_text("Next suggested difficulty")).to_be_visible()
            page.screenshot(path=SHOTS / "06_quiz.png", full_page=True)
            page.goto(BASE + "/quiz")
            page.get_by_label("Subject").fill("Biology")
            page.get_by_label("Topic").fill("Human Body")
            expect(page.get_by_text("Suggested difficulty:")).to_be_visible()
            expect(page.get_by_text("concept-1")).to_be_visible()
        check("Quiz: feedback, score, adaptive suggestion", quiz)

        def flashcards():
            page.goto(BASE + "/flashcards")
            page.get_by_label("Subject").fill("Chemistry")
            page.get_by_label("Topic").fill("Acids and Bases")
            page.get_by_role("button", name="Create flashcards").click()
            expect(page.get_by_text("[stub front 0]")).to_be_visible()
            page.get_by_role("button", name="Showing question. Click to see answer.").click()
            page.get_by_role("button", name="I know this ✓").click()
            expect(page.get_by_text("1 of 3 marked as known")).to_be_visible()
            page.get_by_role("button", name="Save deck").click()
            page.screenshot(path=SHOTS / "07_flashcards.png", full_page=True)
        check("Flashcards: flip, mark known, save", flashcards)

        def assistant():
            page.goto(BASE + "/assistant")
            page.get_by_label("Your question").fill("What is photosynthesis?")
            page.get_by_role("button", name="Ask", exact=True).click()
            expect(page.get_by_text("[STUB assistant reply]")).to_be_visible()
            page.get_by_role("button", name="Explain it more simply").click()
            expect(page.get_by_text("[STUB assistant reply]")).to_have_count(2)
            page.screenshot(path=SHOTS / "08_assistant.png", full_page=True)
        check("Learning assistant with follow-up", assistant)

        def summarize_paste():
            page.goto(BASE + "/summarize")
            page.get_by_label("Paragraphs or chapter text").fill(
                "The heart is a muscular organ that pumps blood through the body. Blood carries oxygen and "
                "nutrients to cells. Arteries carry blood away from the heart and veins return it.")
            page.locator("label", has_text="Key points").click()
            page.get_by_role("button", name="Summarise", exact=True).click()
            expect(page.get_by_text("Source began with: The heart is a muscular organ")).to_be_visible()
            page.get_by_label("Show original text alongside").check()
            page.get_by_role("button", name="Save", exact=True).click()
            expect(page.get_by_role("button", name="Saved ✓")).to_be_visible()
            page.get_by_role("button", name="Important definitions").click()
            expect(page.get_by_text("Important definitions · English")).to_be_visible()
            page.screenshot(path=SHOTS / "09_summary_paste.png", full_page=True)
        check("Summariser: paste, key points, change format, save", summarize_paste)

        def summarize_pdf():
            page.goto(BASE + "/summarize")
            page.get_by_role("tab", name="Upload a file").click()
            page.locator("input[type=file]").set_input_files(str(tmp / "science.pdf"))
            page.get_by_label("Summary language").select_option("hi")
            page.get_by_role("button", name="Summarise", exact=True).click()
            expect(page.get_by_text("Read text from")).to_be_visible()
            expect(page.get_by_text("Source began with: [Page 1]")).to_be_visible()
            page.screenshot(path=SHOTS / "10_summary_pdf.png", full_page=True)
        check("Summariser: PDF upload with extraction report", summarize_pdf)

        def summarize_docx():
            page.goto(BASE + "/summarize")
            page.get_by_role("tab", name="Upload a file").click()
            page.locator("input[type=file]").set_input_files(str(tmp / "chem.docx"))
            page.get_by_role("button", name="Summarise", exact=True).click()
            expect(page.get_by_text("Source began with: ## Acids and Bases")).to_be_visible()
        check("Summariser: DOCX upload", summarize_docx)

        def summarize_scan():
            page.goto(BASE + "/summarize")
            page.get_by_role("tab", name="Upload a file").click()
            page.locator("input[type=file]").set_input_files(str(tmp / "scan.pdf"))
            page.get_by_role("button", name="Summarise", exact=True).click()
            expect(page.get_by_text("using OCR")).to_be_visible()
        check("Summariser: scanned PDF read with OCR", summarize_scan)

        def bad_file():
            page.goto(BASE + "/summarize")
            page.get_by_role("tab", name="Upload a file").click()
            bad = tmp / "notes.doc"
            bad.write_bytes(b"\xd0\xcf\x11\xe0")
            page.locator("input[type=file]").set_input_files(str(bad))
            expect(page.get_by_text("Old .doc files are not supported")).to_be_visible()
        check("Summariser: unsupported file rejected with message", bad_file)

        def saved_and_offline():
            page.goto(BASE + "/saved")
            expect(page.get_by_text("Fractions – edited by teacher")).to_be_visible()
            page.screenshot(path=SHOTS / "11_saved.png", full_page=True)
            page.wait_for_function("navigator.serviceWorker && navigator.serviceWorker.controller !== null", timeout=10000)
            ctx.set_offline(True)
            page.reload()
            expect(page.get_by_text("You are offline.")).to_be_visible()
            page.get_by_role("link", name="Fractions – edited by teacher").click()
            expect(page.get_by_role("heading", name="[STUB translated] [STUB] Lesson: Fractions", exact=True)).to_be_visible()
            page.screenshot(path=SHOTS / "12_offline_lesson.png", full_page=True)
            page.goto(BASE + "/translate")
            expect(page.get_by_role("button", name="Translate", exact=True)).to_be_disabled()
            ctx.set_offline(False)
        check("Saved materials open offline; AI disabled offline", saved_and_offline)

        def settings():
            page.goto(BASE + "/settings")
            expect(page.get_by_role("table")).to_be_visible()
            page.get_by_label("Allow languages that have not been tested").check()
            page.goto(BASE + "/translate")
            opt = page.locator("select").nth(1).locator("option[value='ta']")
            assert not opt.is_disabled()
            page.goto(BASE + "/settings")
            page.get_by_label("Allow languages that have not been tested").uncheck()
            page.screenshot(path=SHOTS / "13_settings.png", full_page=True)
        check("Settings: matrix + untested toggle", settings)

        def mobile():
            m = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True)
            mp = m.new_page()
            mp.goto(BASE + "/summarize")
            mp.get_by_role("button", name="Menu").click()
            expect(mp.get_by_role("link", name="Lesson generator")).to_be_visible()
            mp.screenshot(path=SHOTS / "14_mobile_menu.png")
            mp.get_by_role("link", name="Lesson generator").click()
            mp.screenshot(path=SHOTS / "15_mobile_lesson.png", full_page=True)
            width = mp.evaluate("document.documentElement.scrollWidth")
            assert width <= 392, f"horizontal overflow on mobile: {width}px"
            m.close()
        check("Mobile layout: menu works, no horizontal overflow", mobile)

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
