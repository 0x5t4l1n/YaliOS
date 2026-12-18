---
description: 'YaliOS is a bare-metal x86_64 kernel, not a Linux userland binary. In Docker it runs as a guest OS inside QEMU BIOS emulation.'
---

# Docker and GHCR

YaliOS is a bare-metal x86_64 kernel, not a Linux userland binary. Inside Docker,
**YaliOS runs as a guest OS inside QEMU BIOS emulation** (`qemu-system-x86_64`
with software TCG emulation by default), so it does not require `--privileged`,
KVM, or physical disk access.

## Run directly from GHCR

```bash
docker run --rm -it ghcr.io/0x5t4l1n/yalios:latest
```

To exit QEMU from the serial console, press `Ctrl+A` followed by `X`.

## Persistent virtual disk usage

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

## Local Docker builds

Build and run the minimal runtime image (`linux/amd64`):

```bash
docker build --platform linux/amd64 -t yalios:local .
docker run --rm -it yalios:local
```

## Containerized development (`build-env`)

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

## Image versioning

Published images in `ghcr.io/0x5t4l1n/yalios` use the following tags:

- `latest` — latest validated build from `main`
- `sha-<commit>` — immutable commit-specific build
- `vX.Y.Z` — semantic version releases from `v*.*.*` Git tags
- `build-env` — containerized Rust/QEMU development and CI environment
