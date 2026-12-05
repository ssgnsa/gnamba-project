#!/usr/bin/env bash
# scripts/pre-commit-secret-guard.sh
#
# Garde-fou REEL (pas seulement une consigne donnée à l'agent) : bloque tout
# commit dont le diff indexé contient un motif ressemblant à un secret.
#
# Installation (une fois, sur le repo) :
#   ln -sf ../../scripts/pre-commit-secret-guard.sh .git/hooks/pre-commit
#   chmod +x .git/hooks/pre-commit .git/hooks/pre-commit
#
# S'applique à TOUT commit, qu'il vienne de l'agent autonome ou de toi.

set -euo pipefail

# --- Non-password secrets (inchangé) ---
PATTERN='(api[_-]?key[[:space:]]*=[[:space:]]*["'\''][A-Za-z0-9_\-]{16,}|secret[[:space:]]*=[[:space:]]*["'\''][A-Za-z0-9_\-]{16,}|BEGIN[ ]?(RSA|EC|OPENSSH|PGP)?[ ]PRIVATE KEY)'

# --- Password literal detection (séparé) ---
PASSWORD_RE='password[[:space:]]*=[[:space:]]*["'\''][^"'\'']*["'\'']'

# Une valeur de password est une référence shell si TOUTE la valeur
# (entre guillemets) est ${NAME} / ${NAME:...} / $NAME avec NAME=[A-Z_][A-Z0-9_]*
is_shell_var_ref() {
  local v="$1"
  [[ "$v" =~ ^\$\{[A-Z_][A-Z0-9_]*:?[^}]*\}$ ]] && return 0
  [[ "$v" =~ ^\$[A-Z_][A-Z0-9_]*$ ]] && return 0
  return 1
}

# Une ligne contient-elle un password LITTÉRAL de 8+ chars ?
# (gère plusieurs password= sur la même ligne)
line_has_literal_password() {
  local line="$1" m v
  while IFS= read -r m; do
    [[ -z "$m" ]] && continue
    v="${m#*=}"                                  # après =
    v="${v#"${v%%[![:space:]]*}"}"               # ltrim
    v="${v#[\"\']}"; v="${v%[\"\']}"             # strip quotes
    is_shell_var_ref "$v" && continue
    [[ ${#v} -ge 8 ]] && return 0
  done < <(printf '%s\n' "$line" | grep -oiE "$PASSWORD_RE" || true)
  return 1
}

DIFF_ADDED=$(git diff --cached -U0 -- . ':(exclude)scripts/pre-commit-secret-guard.sh' \
  | grep '^+' | grep -E '^\+')

MATCHES=$(
  {
    printf '%s\n' "$DIFF_ADDED" | grep -iE "$PATTERN" || true
    while IFS= read -r line; do
      if line_has_literal_password "$line"; then printf '%s\n' "$line"; fi
    done <<< "$DIFF_ADDED"
  } | sed '/^$/d' | sort -u
)

if [[ -n "$MATCHES" ]]; then
  echo "==============================================================" >&2
  echo " COMMIT BLOQUE : motif ressemblant à un secret dans le diff." >&2
  echo " Vérifie manuellement avec : git diff --cached" >&2
  echo " Si c'est un faux positif, ajuste PATTERN dans" >&2
  echo " scripts/pre-commit-secret-guard.sh (ne contourne pas au cas par cas)." >&2
  echo "==============================================================" >&2
  exit 1
fi

exit 0
