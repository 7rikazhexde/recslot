# Rebuild the project environment if needed, then run the formatter check, the linter, the tests
# and the pre-commit hooks (markdownlint included).
# Usage (from anywhere): pwsh -NoProfile -File <repo>\scripts\check.ps1
$ErrorActionPreference = 'Stop'
Set-Location (Split-Path -Parent $PSScriptRoot)

Write-Host '== uv sync' -ForegroundColor Cyan
# A .venv without python.exe (left by an interrupted build) makes uv refuse to rebuild it.
if ((Test-Path .venv) -and -not (Test-Path .venv\Scripts\python.exe)) {
    Write-Host '.venv has no python.exe; removing it so uv can rebuild it' -ForegroundColor Yellow
    Remove-Item -Recurse -Force .venv
}
uv sync --all-extras
if ($LASTEXITCODE -ne 0) {
    Write-Host 'uv sync failed: the environment (.venv) could not be built.' -ForegroundColor Red
    exit $LASTEXITCODE
}

$failed = @()
Write-Host '== ruff format --check' -ForegroundColor Cyan
uv run ruff format --check src tests
if ($LASTEXITCODE -ne 0) { $failed += 'ruff format' }

Write-Host '== ruff check' -ForegroundColor Cyan
uv run ruff check
if ($LASTEXITCODE -ne 0) { $failed += 'ruff check' }

Write-Host '== pytest' -ForegroundColor Cyan
uv run pytest -q
if ($LASTEXITCODE -ne 0) { $failed += 'pytest' }

# pre-commit's --all-files only sees tracked files, so pass every file that would be
# committed (tracked or new, minus .gitignore) explicitly. Hooks that fix files
# (ruff format, ruff check --fix) report a failure when they changed something.
Write-Host '== pre-commit (markdownlint and the other hooks)' -ForegroundColor Cyan
$files = @(git ls-files --cached --others --exclude-standard)
uv run pre-commit run --files @files
if ($LASTEXITCODE -ne 0) { $failed += 'pre-commit' }

if ($failed) {
    Write-Host "FAILED: $($failed -join ', ')" -ForegroundColor Red
    exit 1
}
Write-Host 'ALL OK' -ForegroundColor Green
