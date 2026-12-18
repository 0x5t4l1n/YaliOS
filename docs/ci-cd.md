---
description: 'How YaliOS CI builds, lints and boots the kernel image, and how the GHCR publishing workflow releases the Docker images.'
---

# CI/CD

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
