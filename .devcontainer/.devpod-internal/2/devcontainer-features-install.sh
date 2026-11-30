#!/bin/sh
set -e

on_exit () {
	[ $? -eq 0 ] && exit
	echo 'ERROR: Feature "Диспетчеры запуска контейнера" (./features/consumer/runtime-hooks) failed to install!'
}

trap on_exit EXIT

set -a
. ../devcontainer-features.builtin.env
. ./devcontainer-features.env
set +a

echo ===========================================================================

echo 'Feature       : Диспетчеры запуска контейнера'
echo 'Description   : Устанавливает последовательные диспетчеры create/start/attach. Вызываются явно из devcontainer.json, без lifecycle-деклараций Feature.'
echo 'Id            : ./features/consumer/runtime-hooks'
echo 'Version       : 1.0.0'
echo 'Documentation : '
echo 'Options       :'
echo '    USERNAME="atlas"'
echo 'Environment   :'
printenv
echo ===========================================================================

chmod +x ./install.sh
./install.sh
