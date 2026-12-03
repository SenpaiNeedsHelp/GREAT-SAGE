#!/usr/bin/env bash
set -u

missing_required=0

report() {
  local status="$1"
  local dependency="$2"
  local version="${3:-}"
  printf '%-8s | %-24s | %s\n' "$status" "$dependency" "$version"
}

check_command() {
  local name="$1"
  local required="$2"
  shift 2
  if ! command -v "$name" >/dev/null 2>&1; then
    report "MISSING" "$name" "not installed"
    if [[ "$required" == "yes" ]]; then
      missing_required=1
    fi
    return
  fi
  local version
  version="$("$@" 2>&1 | head -n 1)" || version="installed; version check failed"
  report "PASS" "$name" "$version"
}

printf '%-8s | %-24s | %s\n' "STATUS" "DEPENDENCY" "DETECTED VERSION / DETAIL"
check_command git yes git --version
check_command python3 yes python3 --version

if python3 -m pip --version >/dev/null 2>&1; then
  report "PASS" "python3 -m pip" "$(python3 -m pip --version)"
else
  report "MISSING" "python3 -m pip" "module unavailable"
  missing_required=1
fi

if python3 -m venv --help >/dev/null 2>&1; then
  report "PASS" "python3 venv" "module available"
else
  report "MISSING" "python3 venv" "module unavailable"
  missing_required=1
fi

check_command curl yes curl --version
check_command make yes make --version

if command -v docker >/dev/null 2>&1; then
  report "PASS" "Docker Engine CLI" "$(docker --version 2>&1 | head -n 1)"
  if docker_info_output="$(docker info 2>&1)"; then
    report "PASS" "Docker Engine daemon" "responding"
  elif grep -qi "permission denied" <<<"$docker_info_output"; then
    report "BLOCKED" "Docker Engine daemon" "current user lacks Docker socket permission"
    missing_required=1
  else
    report "BLOCKED" "Docker Engine daemon" "CLI installed but daemon unavailable"
    missing_required=1
  fi
  if docker compose version >/dev/null 2>&1; then
    report "PASS" "Docker Compose" "$(docker compose version 2>&1 | head -n 1)"
  else
    report "MISSING" "Docker Compose" "plugin unavailable"
    missing_required=1
  fi
else
  report "MISSING" "Docker Engine" "not installed"
  report "MISSING" "Docker Compose" "not available without Docker"
  missing_required=1
fi

if command -v psql >/dev/null 2>&1; then
  report "PASS" "PostgreSQL client" "$(psql --version 2>&1 | head -n 1)"
else
  report "NOT REQUIRED" "PostgreSQL client" "optional; PostgreSQL runs in Compose"
fi

if [[ -x .venv/bin/dnstwist ]]; then
  report "PASS" "dnstwist" "$(.venv/bin/dnstwist --version 2>&1 | head -n 1)"
elif command -v dnstwist >/dev/null 2>&1; then
  report "PASS" "dnstwist" "$(dnstwist --version 2>&1 | head -n 1)"
else
  report "WARNING" "dnstwist" "not found; install project dependencies in .venv"
fi

if df -h . >/dev/null 2>&1; then
  report "PASS" "Available disk space" "$(df -h . | awk 'NR == 2 {print $4 " available on " $6}')"
else
  report "WARNING" "Available disk space" "could not determine"
fi

if command -v ss >/dev/null 2>&1; then
  if ss -ltn '( sport = :5432 )' 2>/dev/null | grep -q LISTEN; then
    report "WARNING" "Host port 5432" "in use; do not start Compose on this port"
  else
    report "PASS" "Host port 5432" "available"
  fi
else
  report "WARNING" "Host port 5432" "ss unavailable; cannot verify"
fi

exit "$missing_required"
