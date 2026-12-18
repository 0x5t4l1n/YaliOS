---
description: 'Prerequisites and commands to build YaliOS with cargo bootimage and boot it in QEMU, plus the built-in yali> shell commands.'
---

# Getting started

## Prerequisites

- Rustup with the nightly toolchain
- `bootimage`: `cargo install bootimage`
- QEMU with `qemu-system-x86_64` on `PATH`

On Windows, install QEMU separately and add its installation directory to
`PATH` before running the commands below.

## Build and run

```text
cargo bootimage
cargo bootimage run
```

The kernel writes `YaliOS 0.1` and `Kernel online` to VGA text memory. The
same banner is sent to COM1, so `cargo bootimage run` displays it in the QEMU
terminal and exits only when QEMU is closed.

The generated disk image is placed under `target\x86_64-...\debug\bootimage-yali_os.bin`.

After boot, the serial console shows a `yali>` prompt. Input can come from
COM1 (the QEMU serial terminal) or a directly attached PS/2 keyboard. The
shell supports `help`, `about`, `version`, `clear`, `echo <text>`, `pwd`, `ls`,
`cd`, `mkdir`, `touch`, `cat`, `write <path> <text>`, `rm`, `mv`, and `cp`.
`ls` accepts `-a`, `-l`, and combined `-la`/`-al`,
plus backspace and Enter editing in a fixed 128-byte command buffer.
