---
description: 'Build, install and test a persistent YaliOS disk image with build-install-test.cmd, then run it interactively with run-shell.cmd.'
---

# Install and persistence test

Run `build-install-test.cmd` from Windows. It builds the boot image, creates a
fresh 64 MiB image under `target\installed-vhd\yali-os.img`, installs the
bootloader/kernel image at LBA 0, and runs two QEMU boots. The first boot
explicitly formats the newly created image with `format /dev/yali-test` and
writes a file; the second boot mounts the same image and reads it back.

To launch that installed image interactively afterward, run `run-shell.cmd`.
The workflow only creates and overwrites the exact image inside `target` and
does not touch physical disks or Windows boot configuration.
