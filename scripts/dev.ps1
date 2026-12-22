<#
.SYNOPSIS
    Beginner-friendly Windows PowerShell helper matching the Makefile targets.
.EXAMPLE
    .\scripts\dev.ps1 up
    .\scripts\dev.ps1 backend
    .\scripts\dev.ps1 frontend
    .\scripts\dev.ps1 test
    .\scripts\dev.ps1 verify
#>
param(
    [Parameter(Position = 0)]
    [ValidateSet("up", "down", "logs", "migrate", "seed", "backend", "frontend", "test", "lint", "typecheck", "verify")]
    [string]$Task = "verify"
)

$ErrorActionPreference = "Stop"
$RepoRoot = Resolve-Path (Join-Path $PSScriptRoot "..")

switch ($Task) {
    "up" {
        if (Get-Command docker-compose -ErrorAction SilentlyContinue) {
            docker-compose -f "$RepoRoot\docker-compose.yml" up -d --build
        } else {
            docker compose -f "$RepoRoot\docker-compose.yml" up -d --build
        }
    }
    "down" {
        if (Get-Command docker-compose -ErrorAction SilentlyContinue) {
            docker-compose -f "$RepoRoot\docker-compose.yml" down
        } else {
            docker compose -f "$RepoRoot\docker-compose.yml" down
        }
    }
    "logs" {
        if (Get-Command docker-compose -ErrorAction SilentlyContinue) {
            docker-compose -f "$RepoRoot\docker-compose.yml" logs -f
        } else {
            docker compose -f "$RepoRoot\docker-compose.yml" logs -f
        }
    }
    "migrate" {
        Push-Location "$RepoRoot\backend"
        try { alembic upgrade head } finally { Pop-Location }
    }
    "seed" {
        & "$RepoRoot\backend\.venv\Scripts\python.exe" "$RepoRoot\backend\scripts\seed_bluebird.py"
    }
    "backend" {
        Push-Location "$RepoRoot\backend"
        try { uvicorn app.main:app --reload --port 8000 } finally { Pop-Location }
    }
    "frontend" {
        Push-Location "$RepoRoot\frontend"
        try { npm run dev } finally { Pop-Location }
    }
    "test" {
        Push-Location "$RepoRoot\backend"
        try { pytest } finally { Pop-Location }
        Push-Location "$RepoRoot\frontend"
        try { npm test } finally { Pop-Location }
    }
    "lint" {
        Push-Location "$RepoRoot\backend"
        try { ruff check app tests } finally { Pop-Location }
        Push-Location "$RepoRoot\frontend"
        try { npm run lint } finally { Pop-Location }
    }
    "typecheck" {
        Push-Location "$RepoRoot\backend"
        try { mypy app } finally { Pop-Location }
        Push-Location "$RepoRoot\frontend"
        try { npm run typecheck } finally { Pop-Location }
    }
    "verify" {
        & $PSCommandPath lint
        & $PSCommandPath typecheck
        & $PSCommandPath test
    }
}
