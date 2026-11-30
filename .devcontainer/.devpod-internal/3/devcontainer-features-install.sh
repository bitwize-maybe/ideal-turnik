#!/bin/sh
set -e

on_exit () {
	[ $? -eq 0 ] && exit
	echo 'ERROR: Feature "Hermes lifecycle home initialization" (./features/consumer/hermes-home) failed to install!'
}

trap on_exit EXIT

set -a
. ../devcontainer-features.builtin.env
. ./devcontainer-features.env
set +a

echo ===========================================================================

echo 'Feature       : Hermes lifecycle home initialization'
echo 'Description   : Links image-installed Hermes PM tools and dependencies into the runtime home and seeds missing user defaults. Never downloads or installs software into HOME.'
echo 'Id            : ./features/consumer/hermes-home'
echo 'Version       : 3.0.0'
echo 'Documentation : '
echo 'Options       :'
echo '    INSTALLERSHA256=""
    USERNAME="atlas"
    VERSION=""'
echo 'Environment   :'
printenv
echo ===========================================================================

chmod +x ./install.sh
./install.sh
