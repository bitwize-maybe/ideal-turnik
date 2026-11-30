#!/usr/bin/env bash
set -euo pipefail

script_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
bash "$script_dir/prerequisites.sh"

umask 077

for name in clients.json endpoint.crt endpoint.key caddy-ca.crt a2a-ca.crt; do
    if [[ ! -f "/run/agent-pki/$name" || ! -r "/run/agent-pki/$name" ]]; then
        printf '/run/agent-pki/%s must be a readable regular file. Provision host PKI and check UID mapping.\n' "$name" >&2
        exit 1
    fi
done

configuration="$HOME/.config/agents"
[[ ! -L "$HOME/.config" && ! -L "$configuration" ]] || {
    printf '%s\n' 'Refusing symlinked agent configuration directory.' >&2
    exit 1
}
mkdir -p "$configuration"
bundle=$(mktemp "$configuration/ca-bundle.pem.XXXXXX")
trap 'rm -f -- "$bundle"' EXIT

{
    cat /etc/ssl/certs/ca-certificates.crt
    printf '\n'
    cat /run/agent-pki/caddy-ca.crt
    printf '\n'
    cat /run/agent-pki/a2a-ca.crt
    printf '\n'
} > "$bundle"

mv -T -- "$bundle" "$configuration/ca-bundle.pem"
