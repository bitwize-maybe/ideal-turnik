#!/usr/bin/env bash

export DBUS_SESSION_BUS_ADDRESS=unix:path=/usr/local/share/agent-runtime/bus
export SSL_CERT_FILE=/usr/local/share/agent-runtime/ca-bundle.pem
export REQUESTS_CA_BUNDLE=/usr/local/share/agent-runtime/ca-bundle.pem
export NODE_EXTRA_CA_CERTS=/usr/local/share/agent-runtime/ca-bundle.pem
export CURL_CA_BUNDLE=/usr/local/share/agent-runtime/ca-bundle.pem
export GIT_SSL_CAINFO=/usr/local/share/agent-runtime/ca-bundle.pem
