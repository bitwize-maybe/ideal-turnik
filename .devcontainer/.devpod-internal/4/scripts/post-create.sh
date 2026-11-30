#!/usr/bin/env bash
set -euo pipefail

script_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
bash "$script_dir/prerequisites.sh"

source="$HOME/.local/share/chezmoi"
if [[ ! -e "$source" && ! -L "$source" ]]; then
    mkdir -p "$HOME/.local/share"
    git clone --depth 1 "${AGENT_DOTFILES_REPO:?Set AGENT_DOTFILES_REPO}" "$source"
elif [[ -L "$source" || ( ! -d "$source/.git" && ! -f "$source/.git" ) ]]; then
    printf '%s\n' "$source already exists but is not a non-symlink Git checkout; it was left unchanged." >&2
    exit 1
fi

chezmoi --source "$source" init --promptDefaults
mkdir -p "$HOME/.config/nvim"
chezmoi --source "$source" apply --force --exclude scripts "$HOME/.config/nvim/lazy-lock.json"
printf 'Before chezmoi apply: DBUS_SESSION_BUS_ADDRESS=<%s>\n' "${DBUS_SESSION_BUS_ADDRESS-}"
chezmoi --source "$source" apply --force

tpm="$HOME/.tmux/plugins/tpm"
if [[ ! -e "$tpm" && ! -L "$tpm" ]]; then
    mkdir -p "$HOME/.tmux/plugins"
    git clone --depth 1 https://github.com/tmux-plugins/tpm "$tpm"
fi

bash "$tpm/bin/install_plugins"
nvim --headless '+Lazy! sync' '+qa'
