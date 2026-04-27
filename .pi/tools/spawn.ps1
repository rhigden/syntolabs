# spawn.ps1 — Spawn a Pi subagent in the target workspace
# Usage: .\spawn.ps1 <agent-name>
# Agents: bart|ceo, roberto|sdr|cso, bret|cmo, fletcher|cto, revops

param(
    [Parameter(Mandatory=$true)]
    [string]$Agent
)

$projectRoot = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)

switch ($Agent.ToLower()) {
    { $_ -in @("bart","ceo") } {
        $target = Join-Path $projectRoot ".workspace"
    }
    { $_ -in @("roberto","sdr","cso","rsdr") } {
        $target = Join-Path $projectRoot "outbound\.workspace"
    }
    { $_ -in @("bret","cmo") } {
        $target = Join-Path $projectRoot "growth\.workspace"
    }
    { $_ -in @("fletcher","cto") } {
        $target = Join-Path $projectRoot "landingpage"
    }
    "revops" {
        $target = Join-Path $projectRoot "operations\.workspace"
    }
    default {
        Write-Host "Unknown agent: $Agent" -ForegroundColor Red
        Write-Host "Valid: bart, roberto, bret, fletcher, revops"
        exit 1
    }
}

Write-Host "→ Spawning Pi for '$Agent' in: $target" -ForegroundColor Cyan
Set-Location $target
pi
