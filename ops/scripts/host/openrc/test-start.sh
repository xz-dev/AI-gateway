#!/bin/sh
# Exercise the OpenRC start function without touching Docker or waiting for boot.
set -eu
AI_GATEWAY_DIR=$(mktemp -d)
trap 'rm -rf "$AI_GATEWAY_DIR"' EXIT
. "$(dirname "$0")/ai-gateway"
mkdir "$AI_GATEWAY_DIR/.ai-ops-state"
log=$AI_GATEWAY_DIR/calls
ebegin() { :; }
ewarn() { :; }
eerror() { :; }
eend() { return "$1"; }
sleep() { echo "delay $1" >> "$log"; }
timeout() {
	case "$*" in
		'180 docker compose up -d --no-build') echo normal >> "$log" ;;
		'180 docker compose up -d --no-build --pull never --no-recreate --wait --wait-timeout 150') echo retry >> "$log" ;;
		*) echo "unexpected $*" >> "$log"; return 1 ;;
	esac
	[ "$(grep -c '^[nr]' "$log")" -ge "$succeed_at" ]
}
check() {
	succeed_at=$1
	: > "$log"
	if start; then result=ok; else result=failed; fi
	actual="$result $(awk '/^normal$/{n++} /^retry$/{r++} /^delay 60$/{d++} END{print n+0,r+0,d+0}' "$log")"
	[ "$actual" = "$2" ] || { echo "expected '$2', got '$actual'" >&2; exit 1; }
}
check 1 'ok 1 0 0'
check 3 'ok 3 0 0'
check 5 'ok 3 2 2'
check 9 'failed 3 5 5'
mkdir "$AI_GATEWAY_DIR/.ai-ops-state/front-component.lock"
check 4 'failed 3 0 1'
rmdir "$AI_GATEWAY_DIR/.ai-ops-state/front-component.lock"
(
	flock -n 8
	check 4 'failed 3 0 1'
) 8>"$AI_GATEWAY_DIR/.config-rollout.lock"
