#!/usr/bin/env bash
set -euo pipefail

[[ $(id -u) == 0 ]] || exit 1
user=${USERNAME:-atlas}
account=$(getent passwd "$user")
IFS=: read -r user password uid gid gecos home shell <<< "$account"
[[ $uid != 0 && $home == /* && -d $home && ! -L $home ]] || exit 1
script_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
destination=/usr/local/libexec/devcontainer/features/ssh-trust
install -d -m 0755 "$destination"
printf 'runtime_user=%q\nruntime_home=%q\n' "$user" "$home" > "$destination/settings.sh"
chmod 0644 "$destination/settings.sh"
install -m 0644 "$script_dir/seed.sh" "$destination/seed.sh"
hooks=/usr/local/libexec/devcontainer/hooks
install -d -m 0755 "$hooks/create" "$hooks/start"
ln -s -- "$destination/seed.sh" "$hooks/create/10-ssh-trust.sh"
ln -s -- "$destination/seed.sh" "$hooks/start/10-ssh-trust.sh"
