# Security

## API keys

- AI keys are read on the server from `backend/.env`, which is git-ignored. They are never sent to the browser, put in URLs or written to logs.
- `backend/.env.example` holds the setting names with empty values. Use `scripts/setup_keys.ps1` or `scripts/setup_keys.sh` to fill in a key without it showing on screen.
- Run `python scripts/check_secrets.py` before committing or sharing the project.

## What the app protects

- Passwords are hashed; the session is an httpOnly cookie; every change needs the `X-Requested-With: vidya` header; repeated failed logins are locked out.
- Teacher-only actions (review, class management, assignments) are checked on the server.
- 3D challenge rounds are signed with `CHALLENGE_SECRET`, marked on the server and can be checked only once.
- The learning assistant answers only school-subject questions. User text is passed to the AI as untrusted data.
- Rate limits apply to AI routes, LiveTalk rooms, class joins and 3D generation.

## Known limits

- XP for STEM and village practice is calculated from scores the browser reports, so a determined student can inflate it. 3D challenge scores are server-checked.
- Wrong class-code guesses are also counted per IP address, so many students behind one school network share a limit.
- LiveTalk is open to anyone who can reach the server unless `LIVETALK_REQUIRE_LOGIN=1`. Set it for any shared deployment, since speech translation is billed per minute.
- Set `COOKIE_SECURE=1` when serving over HTTPS.
- There is no parental-consent flow. Use with real students should go through a school.

## Reporting a problem

Please open a private security advisory on the GitHub repository instead of a public issue.
