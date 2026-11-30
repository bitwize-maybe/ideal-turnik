#!/usr/bin/env bash
set -euo pipefail

[[ $(id -u) == 0 ]] || exit 1
user=${USERNAME:-atlas}
account=$(getent passwd "$user")
IFS=: read -r user password uid gid gecos home shell <<< "$account"
[[ $uid != 0 && $home == /* && -d $home && ! -L $home ]] || exit 1
script_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
destination=/usr/local/libexec/devcontainer
install -d -m 0755 "$destination" "$destination/env.d" "$destination/hooks/create" "$destination/hooks/start" "$destination/hooks/attach"
install -m 0755 "$script_dir/scripts/dispatch.sh" "$destination/dispatch"
install -m 0644 "$script_dir/scripts/runtime-user.sh" "$destination/runtime-user.sh"
printf 'runtime_user=%q\nruntime_home=%q\n' "$user" "$home" > "$destination/settings.sh"
chmod 0644 "$destination/settings.sh"
for phase in create start attach; do
    ln -s -- "$destination/dispatch" "$destination/on-container-$phase"
done
