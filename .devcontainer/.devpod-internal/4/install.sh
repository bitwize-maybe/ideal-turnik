#!/usr/bin/env bash
set -euo pipefail

if [[ $(id -u) != 0 ]]; then
    printf '%s\n' 'Agent runtime Feature installation must run as root during the image build.' >&2
    exit 1
fi

case "$BUSMODE" in
    filtered) bus_socket=/run/devcontainer-secrets/bus ;;
    session) bus_socket=/run/host-session-bus ;;
    *) printf '%s\n' 'Unsupported bus mode.' >&2; exit 1 ;;
esac

user=${USERNAME:-atlas}
[[ -n $user ]] || {
    printf '%s\n' 'Set username or configure a non-root _REMOTE_USER.' >&2
    exit 1
}
account=$(getent passwd "$user") || {
    printf '%s\n' 'The runtime account must exist before installing agent-runtime.' >&2
    exit 1
}
IFS=: read -r user password uid gid gecos home shell <<< "$account"
[[ $uid != 0 && $home == /* && -d $home && ! -L $home ]] || {
    printf '%s\n' 'The runtime account must be non-root with an existing absolute, non-symlink home.' >&2
    exit 1
}

script_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
destination=/usr/local/libexec/devcontainer/features/agent-runtime
shared=/usr/local/share/agent-runtime
[[ ! -L $shared ]] || {
    printf '%s\n' 'Refusing a symlinked agent-runtime shared directory.' >&2
    exit 1
}
install -d -m 0755 "$shared"
ln -s -- "$home/.config/agents/ca-bundle.pem" "$shared/ca-bundle.pem"
ln -s -- "$bus_socket" "$shared/bus"
install -d -m 0755 "$destination"
printf 'bus_mode=%q\nruntime_user=%q\nruntime_home=%q\nbus_socket=%q\n' \
    "$BUSMODE" "$user" "$home" "$bus_socket" > "$destination/settings.sh"
chmod 0644 "$destination/settings.sh"
install -m 0644 \
    "$script_dir/scripts/prerequisites.sh" \
    "$script_dir/scripts/on-create.sh" \
    "$script_dir/scripts/post-create.sh" \
    "$destination/"
environment=/usr/local/libexec/devcontainer/env.d
install -d -m 0755 "$environment"
install -m 0644 "$script_dir/scripts/environment.sh" "$environment/20-agent-runtime.sh"
hooks=/usr/local/libexec/devcontainer/hooks
install -d -m 0755 "$hooks/create" "$hooks/start"
ln -s -- "$destination/on-create.sh" "$hooks/create/20-agent-ca.sh"
ln -s -- "$destination/post-create.sh" "$hooks/create/40-agent-dotfiles.sh"
ln -s -- "$destination/on-create.sh" "$hooks/start/20-agent-ca.sh"
