#!/usr/bin/env bash
set -euo pipefail

fail() {
    printf '%s\n' "$*" >&2
    exit 1
}

script_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
source "$script_dir/settings.sh"
[[ $(id -u) != 0 ]] || fail 'Runtime setup must run as the non-root remote user.'
account=$(getent passwd "$(id -u)") || fail 'The runtime user has no passwd entry.'
IFS=: read -r username password uid gid gecos expected_home shell <<< "$account"
[[ $username == "$runtime_user" && $expected_home == "$runtime_home" ]] || fail 'Runtime setup must use the account and home selected when installing agent-runtime.'
[[ $HOME == "$expected_home" && ! -L "$HOME" && -d "$HOME" && -O "$HOME" ]] || fail 'HOME must be the runtime user-owned passwd home, not a symlink.'

[[ $(readlink -- /usr/local/share/agent-runtime/ca-bundle.pem) == "$runtime_home/.config/agents/ca-bundle.pem" ]] || fail 'The installed CA link does not match the configured runtime home.'
if [[ ${DBUS_SESSION_BUS_ADDRESS:-} != unix:path=/usr/local/share/agent-runtime/bus ]]; then
    printf 'D-Bus: фактический адрес=%q; ожидаемый адрес=%q\n' \
        "${DBUS_SESSION_BUS_ADDRESS-<unset>}" 'unix:path=/usr/local/share/agent-runtime/bus' >&2
    printf 'D-Bus: пользователь=%q; UID=%q; режим=%q; целевой сокет=%q\n' \
        "$username" "$uid" "$bus_mode" "$bus_socket" >&2
    fail 'Use the Feature-provided stable bus address and select its target through busMode.'
fi
[[ $(readlink -- /usr/local/share/agent-runtime/bus) == "$bus_socket" ]] || fail 'The installed bus link does not match the configured bus mode.'

if [[ $bus_mode == filtered ]]; then
    [[ ! -L /run/devcontainer-secrets && -d /run/devcontainer-secrets ]] || fail 'The host devcontainer-secrets directory must already exist and be mounted read-only.'
    [[ ! -L /run/devcontainer-secrets/bus && -S /run/devcontainer-secrets/bus ]] || fail 'Filtered D-Bus socket unavailable: start the host xdg-dbus-proxy service before starting the container.'
fi
