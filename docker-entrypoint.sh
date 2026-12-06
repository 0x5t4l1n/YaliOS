#!/bin/sh
set -eu

BOOTIMAGE="/opt/yalios/bootimage-yali_os.bin"
DATA_DIR="${YALIOS_DATA_DIR:-/data}"
PERSISTENT_IMG="${DATA_DIR}/yali-os.img"
DISK_SIZE_BYTES="${YALIOS_DISK_SIZE:-67108864}"

if [ -d "${DATA_DIR}" ] && [ -w "${DATA_DIR}" ]; then
    DISK_IMG="${PERSISTENT_IMG}"
    if [ ! -f "${DISK_IMG}" ]; then
        echo "Initializing persistent 64 MiB YaliOS disk image at ${DISK_IMG}..." >&2
        truncate -s "${DISK_SIZE_BYTES}" "${DISK_IMG}"
        dd if="${BOOTIMAGE}" of="${DISK_IMG}" conv=notrunc status=none
    fi
else
    DISK_IMG="/tmp/yali-os.img"
    truncate -s "${DISK_SIZE_BYTES}" "${DISK_IMG}"
    dd if="${BOOTIMAGE}" of="${DISK_IMG}" conv=notrunc status=none
fi

exec qemu-system-x86_64 \
    -machine pc \
    -cpu qemu64 \
    -m "${YALIOS_MEMORY:-128M}" \
    -boot order=c \
    -drive "format=raw,file=${DISK_IMG}" \
    -serial mon:stdio \
    -display none \
    -no-reboot \
    "$@"
