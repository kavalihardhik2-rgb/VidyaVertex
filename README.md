# Vidya Vertex

**Bridging languages, empowering learning.** A multilingual, AI-powered learning platform for Indian classrooms. Teachers create bilingual lessons, worksheets, quizzes and flashcards, run classes and see their students' progress. Students ask questions, summarise textbook chapters, explore science through topics, simulations, 3D models and their own village, and revise in the language they understand best.

This version merges the team's STEMVERSE-NOVEXA project into Vidya Vertex as one app: its science content, simulations, question bank, chemistry and formula tools and "Science in my village" module now run inside Vidya Vertex's FastAPI backend and React frontend, together with real teacher and student accounts.

> **Status:** working prototype, built for CODE RUSH (24-hour hackathon, AI for Education and Smart Learning) at IGNITRON 2K26, GM University, December 2026. The modules are covered by automated tests. First live AI translation runs are in `docs/live_eval_runs/`; the output has **not yet been reviewed by fluent speakers or teachers**. Mocked tests are not evidence of live AI quality.

## Screenshots

![Home page](docs/screenshots/home.jpg)

| 3D Explore | Learning assistant |
|---|---|
| ![3D Explore](docs/screenshots/explore3d.jpg) | ![Learning assistant](docs/screenshots/assistant.jpg) |

## Features

Vidya Vertex 3.0 (Enhanced Learning Platform) added teacher review, a glossary, 3D generation and village simulations without changing earlier features: see [docs/UPGRADE_V3.md](docs/UPGRADE_V3.md).


| Module | What it does |
|---|---|
| Translator | Text translation with auto-detect, editable output, “flag as inaccurate”, pronunciation guide, listen, save |
| Voice translation | Speak → editable transcript → translation → spoken output (Chrome/Edge Web Speech API) |
| LiveTalk | Two people talk in two languages: each hears the other translated into their own language live (about 2 s behind), with captions of the original and the translation; room code or invite link, two devices, 18 languages (Gemini Live Translate). See [docs/LIVETALK.md](docs/LIVETALK.md) |
| Lesson generator | Any subject (presets or custom), Classes 1–12, difficulty, length; bilingual side-by-side view; edit; “ask the AI to change it”; .docx export; print |
| Worksheet generator | MCQ, fill in the blanks, true/false, short and long answer; answer key on a separate tab; bilingual copy; .docx |
| Quizzes | One question at a time with instant feedback; scores kept on the device; difficulty suggestion based on the last score |
| Flashcards | From a topic or pasted notes; flip; mark known/still learning |
| Learning assistant | Chat matched to class, subject and language; quick follow-ups; voice input. Answers only school-subject questions (classes 1 to 12): each question is checked first, and anything else gets a short, kind redirect |
| Summariser | Paste text or upload PDF/DOCX/TXT; short, detailed, key points, definitions, exam revision notes; any output language; level-adapted; shows the original alongside; extraction report; OCR for scanned PDFs if Tesseract is installed |
| 3D Explore | 8 interactive 3D models (carbon atom, water, methane, DNA, animal cell, plant cell, layers of the Earth, solar system): rotate, zoom, tap numbered parts for one-line insights, guided tour, "Tell me more", listen, 3 quick questions, AR on supported phones; insights in the student's language (AI-translated, labelled); a maths **Shapes lab** with exact volume and surface area for solids built to the student's own measurements; a "See it in 3D" link on lessons that match a model |
| STEM Lab: science topics | 39 Physics, Chemistry, Biology and Maths topics (Classes 6 to 12), each at three levels (Explorer, Discoverer, Innovator) with formulas, an everyday example, an indicative NCERT chapter link, read-aloud, AI translation into Hindi, Kannada or Telugu, and practice questions from a built-in bank of 83 questions plus generated numeric ones (graded by the server, no AI) |
| STEM Lab: simulations | 19 simulations (projectile, free fall, friction, pendulum, waves, refraction with a ray diagram, circuits, magnets, gas laws, photoelectric effect, reaction rate, pH, photosynthesis, predator and prey, bacteria, natural selection, oxygen in water, dice, sampling). Sliders, a live graph, key values and stated assumptions. Calculated from equations, labelled as simulated |
| Science in my village | 8 rural topics (irrigation, solar, rainwater harvesting, biogas, pumps, weather, farming technology, household electricity) at three levels with a village example, an activity, read-aloud and translation; 5 calculators with fixed formulas (labelled as learning estimates); a check question per topic |
| Chemistry and formulas | Equation balancer (linear algebra), periodic table of all 118 elements with configurations, uses and facts, and a step-by-step formula solver for a fixed library of physics, chemistry and maths formulas |
| Teacher and student accounts | Optional. Sign up as a teacher or student (hashed passwords, httpOnly session cookie, CSRF header, lock-out after 10 failed logins). Teachers create classes with a 6-character code and see each student's activities, score and topics they find hard. Students join with the code; STEM practice, village checks and quiz scores are recorded for their teacher. Change password, delete account. Every learning tool still works without logging in |
| Saved materials | Stored on the device (IndexedDB) and openable offline |
| **3.0** Teacher review of AI content | Everything AI-made can be sent for review: automated checks (structure, answer key, language, reading level, unsupported numbers, glossary terms), then a teacher approves, asks for corrections or rejects, with version history. Only approved material can be assigned to a class; students see the approved version, and drafts are labelled as not approved (`/review`, `/materials`) |
| **3.0** Science glossary | Teachers set the word their school uses for each science term per language; reviewed terms steer every translation and are checked in generated content; teachers see "flag as inaccurate" reports (`/glossary`) |
| **3.0** Generate a 3D model | From a topic, text or textbook file: reuse a matching model, or build one from scientific templates (molecules, atoms 1–20, circuit, bicycle, neuron) with labels, guided tour and quiz, validated GLB in three quality levels, saved to a model library and sent for teacher review. Topics it cannot build fail honestly with a 2D fallback. An AI text-to-3D service can be plugged in (not configured) (`/model-generator`) |
| **3.0** Village simulations | Bicycle, hand water pump, solar panel, pressure cooker and irrigation: controls, animated scene, live charts, formulas with the numbers substituted, assumptions, knowledge check, narration and translation (`/village-sims`) |
| Language settings | Capability matrix for 24 languages × 7 capabilities, per-device voice check, untested-language opt-in |

## Run it

Requirements: Python 3.10+, Node 18+, and an API key for one AI provider (Gemini has a free tier). Translation, education, STEM, 3D, accounts, and classroom routes run in **one FastAPI process**.

### Configure an AI provider (optional for local STEM and 3D tools)

Windows:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\setup_keys.ps1
```

macOS/Linux:

```bash
bash scripts/setup_keys.sh
```

The setup script asks for a provider and accepts the key without echoing it, then writes `backend/.env`. Alternatively, copy `backend/.env.example` to `backend/.env` and set `LLM_PROVIDER`, `GEMINI_API_KEY`, and `GEMINI_MODEL` (or the matching Anthropic/OpenAI-compatible variables). Never put keys in frontend files or commit `.env`. If a key has been shared in chat, rotate it before use. The script also fills `CHALLENGE_SECRET` with a random value, which signs 3D challenge rounds.

### Keeping keys out of GitHub

- Keys live only in `backend/.env` on the machine that runs the server. The browser never receives them; every AI call goes through the server.
- `.gitignore` excludes `.env`, `.env.local`, databases, translation feedback and build output. Only `.env.example` files, with empty values, are committed.
- Before every commit, run `python scripts/check_secrets.py`. It fails if it finds anything that looks like an API key or a private file.
- On GitHub, turn on secret scanning and push protection (repository Settings, then Code security).
- If a key is ever pushed, delete it at the provider straight away and make a new one. Deleting the file in a later commit does not remove it from history.

### Install and start

```powershell
# Backend dependencies
cd backend\phase2_education
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# In a second terminal, install/start the frontend
cd frontend
npm install
npm run dev
```

Start the unified API from `backend\phase2_education`:

```powershell
uvicorn app.unified_main:app --reload --port 8000
```

Open http://localhost:5173/status to check the unified backend. The Vite dev server proxies API requests to `http://127.0.0.1:8000`; set `VIDYA_API_PROXY_TARGET` in `frontend/.env.development` only if you use a different backend address. To serve the built frontend from the same API process, run `npm run build` first; the backend serves `frontend/dist` when present. `scripts\start_all.ps1` opens the backend and frontend terminals.

### Teacher and student accounts

Accounts belong to the Education service and are stored in `backend/phase2_education/data/vidya.db` (created automatically, excluded from git). For a demo, set `SEED_DEMO_ACCOUNTS=1` in `backend/phase2_education/.env`: the server prints a demo teacher and student with random passwords. Teachers can now replace a class code ("New code"), and wrong class-code guesses are locked out after 10 tries for 15 minutes.

### AI providers

| Provider | Settings (in each backend's `.env`) |
|---|---|
| Google Gemini | `GEMINI_API_KEY=...` (model: `GEMINI_MODEL`) |
| Anthropic Claude | `ANTHROPIC_API_KEY=...` (model: `ANTHROPIC_MODEL`) |
| OpenAI / Groq / OpenRouter | `OPENAI_API_KEY=...`, `OPENAI_BASE_URL=...`, `OPENAI_MODEL=...` |
| Local Ollama | `LLM_PROVIDER=openai_compatible`, `OPENAI_BASE_URL=http://localhost:11434/v1`, `OPENAI_MODEL=<model>` |

All AI modules use the provider configured in the unified `backend/.env`. Without a key the app still runs local STEM/3D features and reports that AI generation is unavailable.

### Optional: OCR for scanned PDFs

Install [Tesseract](https://tesseract-ocr.github.io/tessdoc/Installation.html) with the `eng`, `hin`, `kan` and `tel` packs. The Education backend detects it automatically.

## 3D Explore

Model pages now use a Three.js viewer (rotate, zoom, pan, keyboard arrows, numbered hotspots, reset view, reduced motion). "Classic viewer with AR" switches to the older model-viewer, which keeps "View in your room" on supported phones. The library shows subject icons, so no 3D file downloads until a model is opened.

Every model has three challenge modes built from its own hotspots: Discover (tap the named part), Match (label to description) and Challenge (quick questions). The server makes and checks each round, so answers are not in the page, and a logged-in student's score is recorded once per round for their teacher.

The models, hotspots, insights and source notes ("provenance") are in `backend/phase2_education/tools/build_models.py`. After editing it:

```bash
cd backend/phase2_education
python tools/build_models.py      # rewrites frontend/public/models/*.glb and app/models3d/catalogue.json
```

## Tests

```bash
# Phase 1 (no key needed)
cd backend/phase1_translation && pip install -r requirements-dev.txt && pytest      # 37 tests

# Phase 2 (no key needed; Phase 1 is replaced by a test double)
cd backend/phase2_education && pip install -r requirements-dev.txt && pytest        # 400+ tests (results: docs/UPGRADE_V3.md)

# Frontend unit tests (LiveTalk audio and captions; Node's built-in test runner)
cd frontend && npm test

# Browser checks (need Chrome and `pip install playwright`): start the TEST-ONLY stub model
# and the documented test server setup, then run from backend/phase2_education:
python tests/e2e/stub_llm_server.py &     # replies are marked [STUB]
python -I tests/e2e/ui_check.py           # 21 checks
python -I tests/e2e/ui_check_3d.py        # 17 checks: Three.js viewer, classic fallback, challenges
python -I tests/e2e/ui_check_merged.py    # 11 checks (start Phase 2 with a fresh ACCOUNTS_DB)
```

## Live AI evaluation (needs a real key)

```bash
cd backend/phase1_translation && python tools/live_eval.py --limit 5     # translation quality set
cd backend/phase2_education  && python tools/live_eval.py --limit 5     # lessons, quizzes, summaries
cd backend/phase2_education  && python tools/live_check_stem.py         # STEM translations via the unified service
cd backend/phase2_education  && python tools/livetalk_live_check.py languages   # LiveTalk: each language both ways
cd backend/phase2_education  && python tools/livetalk_live_check.py room        # LiveTalk: two people via the server
```

Results go to `docs/live_eval_runs/`. Have a fluent speaker rate them, then update `docs/LIVE_AI_VALIDATION_REPORT.md`.

## Project layout

```
backend/shared/vidya_shared/      shared settings, errors, AI provider adapters, app factory,
                                   language registry (24 languages x capabilities), text safety, chunking
backend/phase1_translation/        Translation module (mounted by the unified app)
  app/routes.py                    /api/translation/* and legacy /translate /translate/structured /translate/validate
                                   /detect-language /feedback /glossary
  app/service.py                   context-aware translation (subject, class, topic, mode)
  app/glossary.py, data/glossary.json   Meaning Lock glossary
  app/validation.py                Accuracy Guardian checks
  app/detect.py, app/feedback.py   language detection, "flag as inaccurate" store
backend/phase2_education/          Unified server entry point + education modules; serves frontend/dist
  app/unified_main.py              one FastAPI process; translation calls dispatch in-process
  app/routes/                      api.py (AI learning tools), stem.py, models3d.py, accounts.py
  app/services/translation_client.py   in-process translation bridge (HTTP only in legacy standalone mode)
  app/models3d/challenges.py       Discover / Match / Challenge rounds (signed, checked on the server)
  app/stem/                        STEM Lab and village content and engines (no AI)
  tools/build_models.py            builds the 3D models and their provenance
frontend/src/services/             config.js, httpClient.js, translationApi.js, api.js (same backend)
frontend/src/components/ThreeViewer.jsx   Three.js model viewer
frontend/src/pages/Status.jsx      service and AI status page
scripts/                           setup_keys.ps1 / .sh, start_all.ps1
docs/                              PRD, PRD_CHANGES (what changed and why), MIGRATION_MAP, API_CONTRACT,
                                   TEST_PLAN, architecture, test report
```

## Honest limitations

- Translation and content generation quality depend on the configured model and have not been measured yet.
- Only English, Hindi, Kannada and Telugu are enabled by default, and all are marked **Experimental** until reviewed. Other languages are “Not tested” and must be enabled explicitly.
- Speech recognition needs Chrome or Edge, and audio is processed by the browser vendor's speech service. Spoken output needs a voice installed on the device.
- Offline mode covers **saved materials only**. Translation and generation need a connection.
- Saved materials live in one browser. Accounts store only classes and scores on the server; lessons and notes are not synced between devices.
- Generated content is not curriculum-approved. Teachers should review it before use.
- Accounts are real but simple: SQLite on one server, no email verification or password reset by email, no parental-consent flow. India's DPDP Rules require verifiable parental consent for children's data, so real use with students should go through a school. Use HTTPS and set `COOKIE_SECURE=1` before putting it on a network.
- Teachers can assign teacher-approved material to a class (3.0), but cannot yet set due dates or collect quiz answers per assignment.
- STEM topic text, village topics and the question bank are in English; other languages come from AI translation on request. The question bank and STEM text come from the STEMVERSE-NOVEXA project. They were checked in December 2026 (answers, 8,100 generated questions recomputed independently, text read for errors) and the textbook links now follow the 2026-27 NCERT books; see docs/TEST_REPORT.md. A teacher should still review content before class, and state boards may use different books.
- Not carried over from STEMVERSE-NOVEXA: games, guided virtual labs with PDF reports, the EVA assistant (Vidya Vertex's learning assistant covers this), the admin dashboard, XP and badges, and its Plotly 3D organ models.
- Nothing has been tested with a live AI model yet (docs/LIVE_AI_VALIDATION_REPORT.md). The build workspace could not reach the AI providers, so run the live evaluation tools with your key before the demo.
- Not built yet from the PRD: the live multilingual classroom (WebSocket), server-side speech-to-text and text-to-speech, React Three Fiber, professionally modelled (Blender) assets, an admin role and PostgreSQL. See docs/PRD_CHANGES.md.
- **3D models are simplified** and built in code. Proportions are sensible (bond angles, Earth's layer depths, 10 base pairs per DNA turn), and each model says where it is not to scale (atom nucleus, Earth's crust, the solar system). They are not medical- or research-grade.
- 3D Explore covers 8 catalogue topics plus 6 maths solids. The 3.0 generator builds more from templates (molecules, atoms 1–20, circuit, bicycle, neuron); other topics fail honestly, because no AI text-to-3D service is configured.
- The English insights are hand-written; translations are made by the AI provider, cached on the device, and marked as not yet reviewed.
- AR ("View in your room", in the classic viewer) appears only on supported phones (mostly Android Chrome with ARCore, or iPhone Safari) and needs HTTPS when the app is hosted.

## Demo script (about 5 minutes)

1. **Home → Language settings:** show the capability matrix and explain what “Experimental” means.
2. **Lesson generator:** Mathematics → Fractions, Class 5, English + Kannada. Generate, view side by side, edit a line, click “Make it simpler”, then save.
3. **Create worksheet from this →** toggle between the student sheet and the answer key, then download the .docx.
4. **Summariser:** upload a textbook PDF chapter, choose Key points, Hindi, Class 6. Show the extraction report and the original side by side.
5. **Student → Quiz:** answer 5 questions and show the feedback and the next-difficulty suggestion.
6. **Translator → Voice:** speak a sentence in Hindi and play the English audio.
6b. **3D Explore → Animal cell:** drag to rotate, tap a numbered part, then run a Discover challenge and show "5 of 5 correct". Open /status to show the unified backend and AI provider state.
7. **Turn off Wi-Fi → Saved materials:** open the saved lesson offline.
