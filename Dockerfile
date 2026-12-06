# syntax=docker/dockerfile:1.7

ARG RUST_TOOLCHAIN=nightly-2026-03-01

# ---------------------------------------------------------------------------
# Stage 1: build-env — reproducible Rust + LLVM + QEMU environment for CI/dev
# ---------------------------------------------------------------------------
FROM debian:bookworm-slim@sha256:e67eeead736ff7bbe258ef088bff683635c561b1fcfefad0806c1df4ab49ce0e AS build-env

ARG RUST_TOOLCHAIN
ENV DEBIAN_FRONTEND=noninteractive \
    RUSTUP_HOME=/usr/local/rustup \
    CARGO_HOME=/usr/local/cargo \
    PATH=/usr/local/cargo/bin:${PATH}

RUN apt-get update && apt-get install -y --no-install-recommends \
        build-essential \
        ca-certificates \
        curl \
        git \
        lld \
        llvm \
        python3 \
        qemu-system-x86 \
    && rm -rf /var/lib/apt/lists/*

RUN curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh -s -- -y \
        --default-toolchain "${RUST_TOOLCHAIN}" \
        --profile minimal \
        --no-modify-path \
    && rustup component add --toolchain "${RUST_TOOLCHAIN}" \
        rust-src \
        llvm-tools-preview \
        rustfmt \
        clippy \
    && cargo install bootimage --locked \
    && rm -rf /usr/local/cargo/registry /usr/local/cargo/git

WORKDIR /workspace

# ---------------------------------------------------------------------------
# Stage 2: builder — compile YaliOS kernel and produce bootable disk image
# ---------------------------------------------------------------------------
FROM build-env AS builder

COPY Cargo.toml rust-toolchain.toml x86_64-yali.json linker.ld ./
COPY .cargo/ .cargo/
COPY src/ src/

RUN --mount=type=cache,target=/usr/local/cargo/registry \
    --mount=type=cache,target=/usr/local/cargo/git \
    --mount=type=cache,target=/workspace/target \
    cargo bootimage --release \
    && cp /workspace/target/x86_64-yali/release/bootimage-yali_os.bin /tmp/bootimage-yali_os.bin

# ---------------------------------------------------------------------------
# Stage 3: runtime — minimal non-root QEMU guest runner
# ---------------------------------------------------------------------------
FROM alpine:3.21@sha256:bc21487101ae47172509130ee1092cc273a831968d64b617776d1f69c81e42ab AS runtime

LABEL org.opencontainers.image.title="YaliOS" \
      org.opencontainers.image.description="Minimal no_std Rust x86_64 operating system running in QEMU BIOS emulation" \
      org.opencontainers.image.url="https://github.com/0x5t4l1n/YaliOS" \
      org.opencontainers.image.source="https://github.com/0x5t4l1n/YaliOS" \
      org.opencontainers.image.licenses="GPL-3.0"

RUN apk upgrade --no-cache \
    && apk add --no-cache qemu-system-x86_64 \
    && addgroup -g 10001 -S yalios \
    && adduser -u 10001 -S -G yalios -h /home/yalios -s /sbin/nologin yalios \
    && mkdir -p /opt/yalios /data \
    && chown -R yalios:yalios /opt/yalios /data

COPY --from=builder --chown=yalios:yalios /tmp/bootimage-yali_os.bin /opt/yalios/bootimage-yali_os.bin
COPY --chmod=0755 docker-entrypoint.sh /usr/local/bin/yalios-entrypoint

USER yalios
WORKDIR /home/yalios

ENTRYPOINT ["/usr/local/bin/yalios-entrypoint"]
