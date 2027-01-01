#!/bin/sh
# Test the OpenRC gate without starting Docker or contacting Tailscale.
set -eu
. "$(dirname "$0")/ai-gateway-tailnet"

ebegin() { :; }
eend() { return "$1"; }
eerror() { :; }
_env_ip=192.0.2.1
sed() { printf '%s\n' "$_env_ip"; }
tailscale() { [ "$*" = 'wait --timeout=180s' ] && [ "$ready" = yes ]; }
ip() { printf '1: tailscale0 inet %s/32 scope global\n' "$address"; }

ready=yes
address=$_env_ip
start || exit 1
ready=no
if start; then exit 1; fi
ready=yes
address=192.0.2.2
if start; then exit 1; fi
_env_ip=
if start; then exit 1; fi
