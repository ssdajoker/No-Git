# No-git PowerShell helpers
function ngf { python -m nogit fix @args }
function ngv { python -m nogit verify @args }
function ngr { python -m nogit release @args }
function ngg { python -m nogit guide @args }
function ngd { python -m nogit doctor @args }
function nga { python -m nogit audit @args }
function ngnet { python -m nogit net @args }
function ngprefetch { python -m nogit prefetch @args }
function ngpush { python -m nogit push @args }
function nghelp { python -m nogit help open @args }
function ngcov { python -m nogit cov @args }

function Get-NogitPromptSegment {
  $cache = ".nogit_cache.json"
  if (Test-Path $cache) {
    try {
      $data = Get-Content $cache | ConvertFrom-Json
      $phase = $data.phase
      $version = $data.version
      $drift = if ($data.drift_guess) { "DRIFT" } else { "" }
      Write-Output "[$phase|$version|$drift]"
    } catch {}
  }
  $status = git status --porcelain 2>$null
  if ($status) { Write-Output "[DIRTY]" }
}
