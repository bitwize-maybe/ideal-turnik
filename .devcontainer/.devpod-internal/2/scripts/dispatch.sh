#!/usr/bin/env bash
set -euo pipefail

[[ $# == 0 ]] || exit 1
name=${0##*/}
case "$name" in
    on-container-create) phase=create ;;
    on-container-start) phase=start ;;
    on-container-attach) phase=attach ;;
    *) printf '%s\n' 'Используйте on-container-create, on-container-start или on-container-attach.' >&2; exit 1 ;;
esac
root=/usr/local/libexec/devcontainer
source "$root/settings.sh"
source "$root/runtime-user.sh"
require_runtime_user "$runtime_user" "$runtime_home"
umask 077
state="$HOME/.local/state/devcontainer-hooks"
for directory in "$HOME/.local" "$HOME/.local/state" "$state"; do
    [[ ! -L $directory ]] || exit 1
    mkdir -p -- "$directory"
    [[ -d $directory && -O $directory ]] || exit 1
done
[[ ! -L $state/dispatch.lock ]] || exit 1
exec 9>"$state/dispatch.lock"
flock -x 9
export LC_COLLATE=C
shopt -s nullglob
for environment in "$root/env.d/"*.sh; do
    source "$environment"
done
for hook in "$root/hooks/$phase/"*.sh; do
    printf '[devcontainer:%s] %s\n' "$phase" "${hook##*/}"
    script=$(readlink -e -- "$hook") || {
        printf '[devcontainer:%s] Недоступен скрипт: %s\n' "$phase" "${hook##*/}" >&2
        exit 1
    }
    if bash "$script" 9>&-; then
        printf '[devcontainer:%s] Готово: %s\n' "$phase" "${hook##*/}"
    else
        status=$?
        printf '[devcontainer:%s] Ошибка %s: %s\n' "$phase" "$status" "${hook##*/}" >&2
        exit "$status"
    fi
done
