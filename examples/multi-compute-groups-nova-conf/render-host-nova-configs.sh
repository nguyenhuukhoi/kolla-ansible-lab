#!/usr/bin/env bash

set -Eeuo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
OUTPUT_DIR="${SCRIPT_DIR}/output"
GROUP_CONFIGS_DIR="${SCRIPT_DIR}/group-configs"

mkdir -p "${OUTPUT_DIR}"
rm -rf "${OUTPUT_DIR}/compute01" "${OUTPUT_DIR}/compute02" "${OUTPUT_DIR}/compute03" "${OUTPUT_DIR}/compute04"

for host in compute01 compute02; do
  mkdir -p "${OUTPUT_DIR}/${host}"
  cp "${GROUP_CONFIGS_DIR}/compute_hdd.nova.conf" "${OUTPUT_DIR}/${host}/nova.conf"
done

for host in compute03 compute04; do
  mkdir -p "${OUTPUT_DIR}/${host}"
  cp "${GROUP_CONFIGS_DIR}/compute_ssd.nova.conf" "${OUTPUT_DIR}/${host}/nova.conf"
done

echo "Generated host-specific nova.conf files in ${OUTPUT_DIR}"
