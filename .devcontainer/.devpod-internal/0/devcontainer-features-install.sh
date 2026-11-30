#!/bin/sh
set -e

on_exit () {
	[ $? -eq 0 ] && exit
	echo 'ERROR: Feature "Staged SSH trust" (./features/consumer/ssh-trust) failed to install!'
}

trap on_exit EXIT

set -a
. ../devcontainer-features.builtin.env
. ./devcontainer-features.env
set +a

echo ===========================================================================

echo 'Feature       : Staged SSH trust'
echo 'Description   : Регистрирует no-replace seeding known_hosts в диспетчерах create/start из read-only монтирования потребителя.'
echo 'Id            : ./features/consumer/ssh-trust'
echo 'Version       : 2.0.0'
echo 'Documentation : '
echo 'Options       :'
echo '    USERNAME="atlas"'
echo 'Environment   :'
printenv
echo ===========================================================================

chmod +x ./install.sh
./install.sh
