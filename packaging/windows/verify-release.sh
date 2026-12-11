#!/usr/bin/env bash
set -euo pipefail

if [[ $# -ne 1 || ! $1 =~ ^v[0-9][0-9A-Za-z._+-]*$ ]]; then
    printf 'Usage: %s v3.18\n' "${0##*/}" >&2
    exit 2
fi

tag=$1
installer=Sorting-Machine-Setup.exe
download="https://github.com/infler6/sorting-machine/releases/download/$tag"
scratch=$(mktemp -d)
cleanup() {
    rm -f -- "$scratch/$installer" "$scratch/SHA256SUMS.txt"
    rmdir -- "$scratch"
}
trap cleanup EXIT

curl --fail --silent --show-error --location --output "$scratch/$installer" "$download/$installer"
curl --fail --silent --show-error --location --output "$scratch/SHA256SUMS.txt" "$download/SHA256SUMS.txt"

expected=$(tr -d '\r\n' < "$scratch/SHA256SUMS.txt")
actual=$(sha256sum --binary -- "$scratch/$installer")
hash=${actual%% *}
if [[ "$hash  $installer" != "$expected" ]]; then
    printf 'Installer checksum mismatch for %s.\n' "$tag" >&2
    exit 1
fi
printf '%s verified: %s\n' "$tag" "$hash"
