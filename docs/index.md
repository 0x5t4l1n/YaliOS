---
description: 'YaliOS: a minimal no_std Rust x86_64 operating system. Build it, boot it in QEMU, run it in Docker, and read how YaliFS and accounts work.'
---

# YaliOS

The first bootable YaliOS kernel: a minimal `no_std` Rust x86_64 kernel that
boots through the `bootloader` crate and runs in QEMU BIOS mode.

## What exists in this first version

- BIOS boot via `bootloader 0.9`
- Rust `no_std` / `no_main` kernel entry point
- VGA text-mode output
- COM1 serial output for headless QEMU runs
- Polling input from COM1 and the PS/2 keyboard (no keyboard IRQs)
- Small fixed-buffer command shell
- Fixed-size persistent YaliFS with basic path and file operations
- Panic handler that reports a kernel panic and halts
- CPU halt loop to avoid spinning while idle
