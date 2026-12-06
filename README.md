# YaliOS

[![CI](https://github.com/0x5t4l1n/YaliOS/actions/workflows/ci.yml/badge.svg)](https://github.com/0x5t4l1n/YaliOS/actions/workflows/ci.yml)
[![Docker Publish](https://github.com/0x5t4l1n/YaliOS/actions/workflows/docker-publish.yml/badge.svg)](https://github.com/0x5t4l1n/YaliOS/actions/workflows/docker-publish.yml)
[![GHCR Package](https://img.shields.io/badge/ghcr.io-0x5t4l1n%2Fyalios-blue?logo=docker)](https://github.com/0x5t4l1n/YaliOS/pkgs/container/yalios)

The first bootable YaliOS kernel: a minimal `no_std` Rust x86_64 kernel that
boots through the `bootloader` crate and runs in QEMU BIOS mode.

## Community

Join the YaliOS community chat:

- **Web:** [chat.w4nn4d13.tech](https://chat.w4nn4d13.tech) — join `#yalios` channel
- **IRC client:** `chat.w4nn4d13.tech` port `6697` (TLS) — channel `#yalios`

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

## Install and persistence test

Run `build-install-test.cmd` from Windows. It builds the boot image, creates a
fresh 64 MiB image under `target\installed-vhd\yali-os.img`, installs the
bootloader/kernel image at LBA 0, and runs two QEMU boots. The first boot
explicitly formats the newly created image with `format /dev/yali-test` and
writes a file; the second boot mounts the same image and reads it back.

To launch that installed image interactively afterward, run `run-shell.cmd`.
The workflow only creates and overwrites the exact image inside `target` and
does not touch physical disks or Windows boot configuration.

## YaliFS

YaliFS is a small fixed-layout filesystem in the installed test disk. It has a
root directory, nested directories, and text files. Paths may be absolute or
relative and support `.` and `..` where applicable. It is limited to 32 nodes,
24-byte names, and 256-byte file contents. Its metadata begins at LBA 2048,
leaving the boot image at the start of the disk. The format uses a superblock,
two metadata sectors, and one fixed data sector per node; it has no allocator,
permissions, timestamps, journaling, or crash recovery.

## Accounts and permissions

An explicit `setup-users` flow creates `root` (UID 0) and `user` (UID 1000),
requiring passwords of at least eight printable characters. Passwords are
stored as salted SHA-256 hashes, never plaintext. The filesystem persists
owners and Unix-style mode bits; `/home/user` is created as a user-owned 0700
directory. `login`, `whoami`, `id`, and root-only `chmod` are available.

This is not yet a secure Linux-style process boundary. The shell still runs in
kernel mode, and there are no ring-3 processes, per-process address spaces, or
capability isolation. Permission checks are kernel filesystem checks for the
authenticated shell credential only; YaliOS does not claim full user
isolation until process support exists.

## What exists in this first version

- BIOS boot via `bootloader 0.9`
- Rust `no_std` / `no_main` kernel entry point
- VGA text-mode output
- COM1 serial output for headless QEMU runs
- Polling input from COM1 and the PS/2 keyboard (no keyboard IRQs)
- Small fixed-buffer command shell
- Fixed-size persistent YaliFS with basic path and file operations

## Hardware discovery milestone

At boot, YaliOS now reports the CPU vendor/basic features, validates the
bootloader-provided memory map, validates an ACPI RSDP checksum when the BIOS
exposes one, and enumerates PCI configuration space. PCI output distinguishes
detected devices, initialized drivers, and usable drivers. The QEMU IDE PIO
path is marked usable only after a real read/write test on the YaliFS sector;
other devices are only detected. This is discovery, not general hardware support: there
is no PCI interrupt routing, allocator, USB, network, framebuffer, or generic
device-driver framework yet.
- Panic handler that reports a kernel panic and halts
- CPU halt loop to avoid spinning while idle

## Docker and GHCR

YaliOS is a bare-metal x86_64 kernel, not a Linux userland binary. Inside Docker,
**YaliOS runs as a guest OS inside QEMU BIOS emulation** (`qemu-system-x86_64`
with software TCG emulation by default), so it does not require `--privileged`,
KVM, or physical disk access.

### Run directly from GHCR

```bash
docker run --rm -it ghcr.io/0x5t4l1n/yalios:latest
```

To exit QEMU from the serial console, press `Ctrl+A` followed by `X`.

### Persistent virtual disk usage

By default, each container run initializes a fresh, disposable 64 MiB virtual
disk without preconfigured user accounts. To persist YaliFS state and user
accounts across container restarts, mount a volume at `/data`:

```bash
docker volume create yalios-data
docker run --rm -it -v yalios-data:/data ghcr.io/0x5t4l1n/yalios:latest
```

If using a host bind mount instead of a named volume, ensure the host directory
is writable by UID/GID `10001` (the non-root `yalios` container user):

```bash
mkdir -p ./yalios-data && chown 10001:10001 ./yalios-data
docker run --rm -it -v "$(pwd)/yalios-data:/data" ghcr.io/0x5t4l1n/yalios:latest
```

### Local Docker builds

Build and run the minimal runtime image (`linux/amd64`):

```bash
docker build --platform linux/amd64 -t yalios:local .
docker run --rm -it yalios:local
```

### Containerized development (`build-env`)

The `build-env` target provides the pinned Rust nightly toolchain, `rust-src`,
`llvm-tools-preview`, `rustfmt`, `clippy`, `lld`, `cargo-bootimage`, and
`qemu-system-x86_64`:

```bash
docker build --platform linux/amd64 --target build-env -t yalios:build-env .

# Run formatting, Clippy, release bootimage build, and QEMU persistence tests
docker run --rm -v "$(pwd):/workspace" yalios:build-env sh -c '
  cargo fmt --check &&
  cargo clippy --bin yali_os &&
  cargo bootimage --release &&
  python3 scripts/test-yalios.py --bootimage target/x86_64-yali/release/bootimage-yali_os.bin
'
```

You can also pull the prebuilt development environment from GHCR:

```bash
docker pull ghcr.io/0x5t4l1n/yalios:build-env
```

### Image versioning

Published images in `ghcr.io/0x5t4l1n/yalios` use the following tags:

- `latest` — latest validated build from `main`
- `sha-<commit>` — immutable commit-specific build
- `vX.Y.Z` — semantic version releases from `v*.*.*` Git tags
- `build-env` — containerized Rust/QEMU development and CI environment

### CI/CD architecture

- **CI (`.github/workflows/ci.yml`):** Runs on pull requests, pushes to `main`,
  and manual dispatch. Builds `build-env`, validates `cargo fmt --check`,
  `cargo clippy --bin yali_os`, `cargo bootimage --release`, and the portable
  two-boot YaliFS/permission test suite (`scripts/test-yalios.py`), verifies
  headless Docker boot output (`YaliOS 0.1`, `Kernel online`, `yali:/>`), and
  scans the runtime image with Trivy.
- **GHCR Publishing (`.github/workflows/docker-publish.yml`):** Runs on pushes
  to `main`, `v*.*.*` tags, and manual dispatch (never on pull requests).
  Publishes `runtime` and `build-env` images to GHCR with `GITHUB_TOKEN`, OCI
  metadata labels, SBOMs, and SLSA build provenance only after full build, boot,
  and Trivy validation passes.

> **Note on GHCR visibility:** After the first workflow publish, verify in
> GitHub **Package settings** that `ghcr.io/0x5t4l1n/yalios` is linked to the
> `0x5t4l1n/YaliOS` repository and set to **Public** visibility if unauthenticated
> `docker pull` is desired.

### Troubleshooting

- **TTY / interactive input issues:** Always pass `-it` (`docker run --rm -it ...`)
  so QEMU receives an interactive TTY for serial input.
- **Bind-mount permission denied on `/data`:** The container runs as non-root
  user `yalios` (UID `10001`). Use a named Docker volume (`-v yalios-data:/data`)
  or `chown 10001:10001` on your host directory.
- **Host architecture:** The image currently targets `linux/amd64`. On Apple
  Silicon or ARM hosts, Docker Desktop runs it via emulation with `--platform linux/amd64`.
