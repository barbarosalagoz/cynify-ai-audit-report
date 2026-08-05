# Run from the cynify-ai-audit-report project directory.
# Review before execution.

$ErrorActionPreference = "Stop"

$paths = @(
  ".venv",
  "__pycache__",
  "src\__pycache__",
  "debug_prompt.txt",
  "live_request_dump.json",
  "live_response_dump.json",
  "repair_request_dump.json",
  "repair_response_dump.json",
  "report.pdf",
  "sample_report_tr.pdf"
)

foreach ($path in $paths) {
  if (Test-Path $path) {
    Remove-Item $path -Recurse -Force
    Write-Host "Removed $path"
  }
}

$gitignore = @"
.venv/
__pycache__/
*.py[cod]
.env
.env.*
!.env.example
debug_prompt.txt
*_request_dump.json
*_response_dump.json
reports/
client-data/
*.pdf
.DS_Store
.vscode/
.idea/
.pytest_cache/
.mypy_cache/
.ruff_cache/
"@

Set-Content -Path ".gitignore" -Value $gitignore -Encoding UTF8
Write-Host "Created .gitignore"

Write-Host "Next:"
Write-Host "1. Replace real client_answers.json with a synthetic fixture."
Write-Host "2. Pin dependencies and create a lock file."
Write-Host "3. Run a secret scan before committing or sharing."
