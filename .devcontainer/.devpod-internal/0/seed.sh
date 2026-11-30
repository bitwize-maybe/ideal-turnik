#!/usr/bin/env bash
set -euo pipefail

fail() {
    printf '%s\n' "$*" >&2
    exit 1
}

script_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
source "$script_dir/settings.sh"
source /usr/local/libexec/devcontainer/runtime-user.sh
require_runtime_user "$runtime_user" "$runtime_home"
[[ $(id -u) != 0 ]] || fail 'SSH trust seeding must run as the non-root remote user.'
account=$(getent passwd "$(id -u)") || fail 'The runtime user has no passwd entry.'
IFS=: read -r username password uid gid gecos expected_home shell <<< "$account"
[[ $HOME == "$expected_home" && ! -L "$HOME" && -d "$HOME" && -O "$HOME" ]] || fail 'HOME must be the runtime user-owned passwd home, not a symlink.'

ssh_dir=$HOME/.ssh
known_hosts=$ssh_dir/known_hosts
source_hosts=/run/host-ssh/known_hosts

[[ ! -L "$ssh_dir" ]] || fail 'Refusing symlink at ~/.ssh.'
if [[ ! -e "$ssh_dir" ]]; then
    mkdir -m 700 -- "$ssh_dir"
fi
[[ -d "$ssh_dir" && -O "$ssh_dir" ]] || fail 'Expected a user-owned ~/.ssh directory.'
[[ ! -L "$known_hosts" ]] || fail 'Refusing symlink at ~/.ssh/known_hosts.'
if [[ -e "$known_hosts" ]]; then
    [[ -f "$known_hosts" && -O "$known_hosts" ]] || fail 'Expected a user-owned regular ~/.ssh/known_hosts file.'
    exit 0
fi

[[ ! -L /run/host-ssh && ! -L "$source_hosts" && -f "$source_hosts" && -r "$source_hosts" ]] || fail 'Expected readable regular host known_hosts at /run/host-ssh/known_hosts without symlinks.'
umask 077
temporary_hosts=$(mktemp "$ssh_dir/.known_hosts.XXXXXX")
trap 'rm -f -- "$temporary_hosts"' EXIT
cat -- "$source_hosts" > "$temporary_hosts"
chmod 600 -- "$temporary_hosts"
ln -T -- "$temporary_hosts" "$known_hosts" || fail 'Could not seed ~/.ssh/known_hosts without overwriting an existing entry.'
