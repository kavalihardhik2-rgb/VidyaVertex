# Writes the unified backend\.env with one AI provider key. The key is typed in here
# and saved only in that git-ignored file.
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Write-Host "Provider: 1) Gemini  2) Anthropic Claude  3) OpenAI-compatible (OpenAI, Groq, OpenRouter)"
$choice = Read-Host "Choose 1, 2 or 3 [1]"
if (-not $choice) { $choice = "1" }
switch ($choice) {
  "1" { $var = "GEMINI_API_KEY"; $prov = "gemini" }
  "2" { $var = "ANTHROPIC_API_KEY"; $prov = "anthropic" }
  "3" { $var = "OPENAI_API_KEY"; $prov = "openai_compatible" }
  default { Write-Host "Unknown choice"; exit 1 }
}
$secure = Read-Host "Paste your $var (hidden)" -AsSecureString
$key = [Runtime.InteropServices.Marshal]::PtrToStringAuto([Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure))
if (-not $key) { Write-Host "No key entered."; exit 1 }
$dir = Join-Path $root "backend"
$envFile = Join-Path $dir ".env"
if (-not (Test-Path $envFile)) { Copy-Item (Join-Path $dir ".env.example") $envFile }
$lines = Get-Content $envFile
foreach ($pair in @(@($var, $key), @("LLM_PROVIDER", $prov))) {
  $name = $pair[0]; $val = $pair[1]; $found = $false
  $lines = $lines | ForEach-Object { if ($_ -match "^$name=") { $found = $true; "$name=$val" } else { $_ } }
  if (-not $found) { $lines += "$name=$val" }
}
if (-not ($lines | Where-Object { $_ -match "^CHALLENGE_SECRET=\S" })) {
  $bytes = New-Object byte[] 32
  [Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
  $secret = "CHALLENGE_SECRET=" + (($bytes | ForEach-Object { $_.ToString("x2") }) -join "")
  if ($lines | Where-Object { $_ -match "^CHALLENGE_SECRET=" }) {
    $lines = $lines | ForEach-Object { if ($_ -match "^CHALLENGE_SECRET=") { $secret } else { $_ } }
  } else { $lines += $secret }
}
Set-Content -Path $envFile -Value $lines -Encoding UTF8
Write-Host "Wrote $envFile"
Write-Host "Done. Start the unified backend, then open http://localhost:5173/status and press 'Test AI now'."
