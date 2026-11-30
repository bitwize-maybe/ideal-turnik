#!/usr/bin/env bash

require_runtime_user() {
    local account username password uid gid gecos home shell
    account=$(getent passwd "$(id -u)") || return 1
    IFS=: read -r username password uid gid gecos home shell <<< "$account"
    if [[ $uid == 0 || $username != "$1" || $home != "$2" || ${HOME:-} != "$home" || -L $home || ! -d $home || ! -O $home ]]; then
        printf '%s\n' 'Runtime-хук должен выполняться выбранным пользователем с его собственным HOME из passwd.' >&2
        return 1
    fi
}
