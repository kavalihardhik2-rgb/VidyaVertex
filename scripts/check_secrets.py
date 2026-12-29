"""Fail if anything that looks like a real API key, or a file that must stay private, is in the project.

Run before every commit or zip:  python scripts/check_secrets.py
"""
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
SKIP_DIRS = {".git", "node_modules", ".venv", "venv", "__pycache__", "dist"}
KEY_PATTERNS = {
    "Google / Gemini key": re.compile(r"AIza[0-9A-Za-z_\-]{30,}|AQ\.[A-Za-z0-9_\-]{30,}"),
    "Anthropic key": re.compile(r"sk-ant-[A-Za-z0-9_\-]{20,}"),
    "OpenAI-style key": re.compile(r"\bsk-(?:proj-)?[A-Za-z0-9]{20,}"),
    "Groq key": re.compile(r"\bgsk_[A-Za-z0-9]{20,}"),
    "Private key block": re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    "Key assigned in a settings line": re.compile(r"^\s*[A-Z_]*(?:API_KEY|SECRET)\s*=\s*['\"]?[A-Za-z0-9_\-\.]{16,}", re.M),
}
PRIVATE_FILES = re.compile(r"(^|/)\.env(\.local)?$|\.db$|\.sqlite3?$|(^|/)feedback\.jsonl$")


def main() -> int:
    problems = []
    for path in ROOT.rglob("*"):
        rel = path.relative_to(ROOT).as_posix()
        if any(part in SKIP_DIRS for part in path.relative_to(ROOT).parts) or not path.is_file():
            continue
        if PRIVATE_FILES.search(rel):
            problems.append(f"{rel}: private file, must not be committed or shared")
            continue
        if path.suffix.lower() in {".png", ".jpg", ".jpeg", ".glb", ".pdf", ".pptx", ".woff2", ".ico"}:
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        for name, pattern in KEY_PATTERNS.items():
            if pattern.search(text):
                problems.append(f"{rel}: {name}")
    for p in problems:
        print("FOUND", p)
    print("No secrets found." if not problems else f"{len(problems)} problem(s). Remove them before committing.")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
