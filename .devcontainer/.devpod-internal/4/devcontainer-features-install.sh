#!/bin/sh
set -e

on_exit () {
	[ $? -eq 0 ] && exit
	echo 'ERROR: Feature "Agent runtime integration" (./features/consumer/agent-runtime) failed to install!'
}

trap on_exit EXIT

set -a
. ../devcontainer-features.builtin.env
. ./devcontainer-features.env
set +a

echo ===========================================================================

echo 'Feature       : Agent runtime integration'
echo 'Description   : Регистрирует runtime-скрипты доверия и dotfiles для явных диспетчеров consumer/runtime-hooks. Не запускает gateway. Монтирования задаёт потребитель.'
echo 'Id            : ./features/consumer/agent-runtime'
echo 'Version       : 3.0.0'
echo 'Documentation : '
echo 'Options       :'
echo '    BUSMODE="filtered"
    USERNAME="atlas"'
echo 'Environment   :'
printenv
echo ===========================================================================

chmod +x ./install.sh
./install.sh
