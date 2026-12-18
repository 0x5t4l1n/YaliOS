---
description: 'Fixes for YaliOS Docker problems: TTY input, bind-mount permissions on /data, and running the image on ARM hosts.'
---

# Troubleshooting

- **TTY / interactive input issues:** Always pass `-it` (`docker run --rm -it ...`)
  so QEMU receives an interactive TTY for serial input.
- **Bind-mount permission denied on `/data`:** The container runs as non-root
  user `yalios` (UID `10001`). Use a named Docker volume (`-v yalios-data:/data`)
  or `chown 10001:10001` on your host directory.
- **Host architecture:** The image currently targets `linux/amd64`. On Apple
  Silicon or ARM hosts, Docker Desktop runs it via emulation with `--platform linux/amd64`.
