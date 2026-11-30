#!/usr/bin/env bash
set -euo pipefail

[[ $(id -u) == 0 ]] || {
    printf '%s\n' 'Hermes lifecycle registration must run as root during the image build.' >&2
    exit 1
}
[[ -f /usr/local/share/devcontainer/hermes/settings.sh && -x /usr/local/bin/hermes ]] || {
    printf '%s\n' 'Install the Hermes image Feature v2 first, in this image or its tooling base. This Feature never installs Hermes into HOME.' >&2
    exit 1
}
source /usr/local/share/devcontainer/hermes/settings.sh
user=${USERNAME:-atlas}
account=$(getent passwd "$user")
IFS=: read -r user password uid gid gecos home shell <<< "$account"
[[ $uid != 0 && $user == "$image_user" && $home == "$image_home" ]] || {
    printf '%s\n' 'Hermes lifecycle initialization must select the same account as the tooling image.' >&2
    exit 1
}
[[ -z ${VERSION:-} || $VERSION == "$image_version" ]] || {
    printf '%s\n' 'The requested Hermes version differs from the tooling image; rebuild that image with the required pin.' >&2
    exit 1
}
[[ -z ${INSTALLERSHA256:-} || $INSTALLERSHA256 == "$image_installer_sha256" ]] || {
    printf '%s\n' 'The requested Hermes installer digest differs from the tooling image.' >&2
    exit 1
}
script_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
destination=/usr/local/libexec/devcontainer/features/hermes-home
install -d -m 0755 "$destination"
printf 'runtime_user=%q\nruntime_home=%q\n' "$user" "$home" > "$destination/settings.sh"
chmod 0644 "$destination/settings.sh"
install -m 0644 "$script_dir/install-user.sh" "$destination/install-user.sh"
hooks=/usr/local/libexec/devcontainer/hooks
install -d -m 0755 "$hooks/create" "$hooks/start"
ln -s -- "$destination/install-user.sh" "$hooks/create/30-hermes-home.sh"
ln -s -- "$destination/install-user.sh" "$hooks/start/25-hermes-home.sh"
