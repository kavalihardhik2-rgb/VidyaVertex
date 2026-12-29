#!/usr/bin/env bash
# Writes backend/.env with one AI provider key. The key is typed in here and saved
# only in that git-ignored file.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
echo "Provider: 1) Gemini  2) Anthropic Claude  3) OpenAI-compatible (OpenAI, Groq, OpenRouter)"
read -r -p "Choose 1, 2 or 3 [1]: " choice; choice=${choice:-1}
case "$choice" in
  1) var=GEMINI_API_KEY; prov=gemini ;;
  2) var=ANTHROPIC_API_KEY; prov=anthropic ;;
  3) var=OPENAI_API_KEY; prov=openai_compatible ;;
  *) echo "Unknown choice"; exit 1 ;;
esac
read -r -s -p "Paste your $var (hidden): " key; echo
[ -n "$key" ] || { echo "No key entered."; exit 1; }
dir="$ROOT/backend"
[ -f "$dir/.env" ] || cp "$dir/.env.example" "$dir/.env"
KEY="$key" VAR="$var" PROV="$prov" python3 - "$dir/.env" <<'PY'
import os, sys, re
p = sys.argv[1]; s = open(p, encoding="utf-8").read()
for name, val in ((os.environ["VAR"], os.environ["KEY"]), ("LLM_PROVIDER", os.environ["PROV"])):
    if re.search(rf"^{name}=.*$", s, flags=re.M):
        s = re.sub(rf"^{name}=.*$", lambda m: f"{name}={val}", s, flags=re.M)
    else:
        s += f"\n{name}={val}\n"
if not re.search(r"^CHALLENGE_SECRET=\S", s, flags=re.M):
    import secrets
    line = "CHALLENGE_SECRET=" + secrets.token_hex(32)
    s = re.sub(r"^CHALLENGE_SECRET=.*$", line, s, flags=re.M) if "CHALLENGE_SECRET=" in s else s + "\n" + line + "\n"
open(p, "w", encoding="utf-8").write(s)
PY
echo "Wrote $dir/.env"
echo "Done. Start the unified backend, then open http://localhost:5173/status and press 'Test AI now'."
