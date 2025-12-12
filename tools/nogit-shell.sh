# Source this file to enable No-git helpers.

# Aliases
alias ngf="python -m nogit fix"
alias ngv="python -m nogit verify"
alias ngr="python -m nogit release"
alias ngg="python -m nogit guide"
alias ngd="python -m nogit doctor"
alias nga="python -m nogit audit"
alias ngnet="python -m nogit net"
alias ngprefetch="python -m nogit prefetch"
alias ngpush="python -m nogit push"
alias nghelp="python -m nogit help open"
alias ngcov="python -m nogit cov"
alias ngb="python -m nogit handoff bundle"
alias ngcap="python -m nogit capsule build"
alias ngcapv="python -m nogit capsule verify"
alias ngdecide="python -m nogit decide"

# Prompt segment: call nogit_prompt_segment to print status.
nogit_prompt_segment() {
  local cache_file=".nogit_cache.json"
  if [ -f "$cache_file" ]; then
    local phase version drift
    phase=$(python - <<'PY'
import json
try:
    data=json.load(open(".nogit_cache.json"))
    print(f"p{data.get('phase','?')}")
    print(data.get('version','?'))
    print("DRIFT" if data.get('drift_guess') else "")
    print("CAP" if data.get('capsule_ready') else "")
    print("NET" if data.get('net_ok') else "")
except Exception:
    pass
PY
)
    set -- $phase
    if [ $# -ge 5 ]; then
      echo "[$1|$2|$3|$4|$5]"
    elif [ $# -ge 4 ]; then
      echo "[$1|$2|$3|$4]"
    elif [ $# -ge 3 ]; then
      echo "[$1|$2|$3]"
    elif [ $# -ge 2 ]; then
      echo "[$1|$2]"
    fi
  fi
  if [ -n "$(git status --porcelain 2>/dev/null)" ]; then
    echo "[DIRTY]"
  fi
}

# Basic bash completion for primary commands
_nogit_completions() {
  COMPREPLY=()
  local cmds="fix verify release guide doctor audit net prefetch push help ci endrun cov handoff capsule decide"
  local cur="${COMP_WORDS[COMP_CWORD]}"
  COMPREPLY=( $(compgen -W "${cmds}" -- ${cur}) )
  return 0
}
complete -F _nogit_completions nogit
