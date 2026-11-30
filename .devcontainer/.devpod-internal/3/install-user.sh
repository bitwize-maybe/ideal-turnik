#!/usr/bin/env bash
set -euo pipefail

script_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
source "$script_dir/settings.sh"
source /usr/local/libexec/devcontainer/runtime-user.sh
require_runtime_user "$runtime_user" "$runtime_home"
command_path=$(command -v hermes) || {
    printf '%s\n' 'The image-installed Hermes command is missing from PATH.' >&2
    exit 1
}
case $(readlink -f -- "$command_path") in
    /usr/local/bin/hermes|/opt/hermes/source/.hermes/bin/hermes) ;;
    *)
        printf 'An existing command shadows image-installed Hermes: %s. Review PATH or that launcher; it was left unchanged.\n' "$command_path" >&2
        exit 1
        ;;
esac
umask 077
root=$(/usr/bin/python3 -I -B -c 'import sys; sys.path.insert(0, "/opt/hermes/source"); from hermes_constants import get_default_hermes_root; print(get_default_hermes_root())')
[[ $root == /* && $root != / && $root != /opt/hermes && ! -L $root ]] || {
    printf '%s\n' 'Hermes requires an absolute, non-symlink user data root separate from /opt/hermes.' >&2
    exit 1
}
if [[ -e $root && ( ! -d $root || ! -O $root ) ]]; then
    printf '%s\n' 'The Hermes data root must be a user-owned directory.' >&2
    exit 1
fi
for name in tools installs; do
    target="/opt/hermes/$name"
    [[ -d $target && -O $target && -w $target ]] || {
        printf '%s must be writable by the Hermes installation owner. Check the image user and UID mapping.\n' "$target" >&2
        exit 1
    }
    if [[ -e "$root/$name" || -L "$root/$name" ]]; then
        [[ -L "$root/$name" && $(readlink -f -- "$root/$name") == "$target" ]] || {
            printf '%s already exists and was left unchanged. Back it up and explicitly relocate it before linking to %s; automatic home migration is disabled.\n' "$root/$name" "$target" >&2
            exit 1
        }
    fi
done
mkdir -p -- "$root"
for name in tools installs; do
    [[ -L "$root/$name" ]] || ln -s -- "/opt/hermes/$name" "$root/$name"
done
seed_skills=false
[[ -e "$root/skills" ]] || seed_skills=true
for name in cron sessions logs pairing hooks image_cache audio_cache memories skills; do
    [[ ! -L "$root/$name" ]] || {
        printf 'Refusing symlinked Hermes state directory: %s\n' "$root/$name" >&2
        exit 1
    }
    mkdir -p -- "$root/$name"
done
if "$seed_skills" && [[ -d /opt/hermes/skills ]]; then
    cp -R -- /opt/hermes/skills/. "$root/skills/"
fi
temporary=
trap '[[ -z $temporary ]] || rm -f -- "$temporary"' EXIT
for name in .env config.yaml; do
    [[ ! -e "$root/$name" && ! -L "$root/$name" && -f "/opt/hermes/$name" ]] || continue
    temporary=$(mktemp "$root/.hermes-default.XXXXXX")
    cat -- "/opt/hermes/$name" > "$temporary"
    ln -T -- "$temporary" "$root/$name"
    rm -f -- "$temporary"
    temporary=
done
