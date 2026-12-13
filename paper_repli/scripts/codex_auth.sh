#!/bin/bash

if [[ -z $CODEX_HOME ]];then
	echo "[ERROR] CODEX_HOME must be set"
	exit 1
fi
mkdir -p -m 700 "$CODEX_HOME"
# Store credentials in this folder instead of the OS keychain.
printf '%s\n' 'cli_auth_credentials_store = "file"' > "$CODEX_HOME/config.toml"
codex login
codex login status
