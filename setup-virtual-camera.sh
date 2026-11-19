#!/bin/sh
set -eu
DEVICE="${1:-/dev/video10}"
INDEX="${DEVICE##*/video}"
case "$INDEX" in ''|*[!0-9]*) echo "Use a device path such as /dev/video10" >&2; exit 2;; esac
if [ ! -e /sys/module/v4l2loopback ]; then
  sudo modprobe v4l2loopback devices=1 video_nr="$INDEX" card_label="GnoMojo Camera" exclusive_caps=1
else
  echo "v4l2loopback is already loaded. Configure it for $DEVICE or unload it first." >&2
  exit 1
fi
echo "Virtual camera ready at $DEVICE. Select GnoMojo Camera in your video-call app."
