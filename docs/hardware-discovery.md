---
description: 'What YaliOS reports at boot: CPU features, the memory map, ACPI RSDP validation and PCI enumeration. Discovery, not general hardware support.'
---

# Hardware discovery

At boot, YaliOS now reports the CPU vendor/basic features, validates the
bootloader-provided memory map, validates an ACPI RSDP checksum when the BIOS
exposes one, and enumerates PCI configuration space. PCI output distinguishes
detected devices, initialized drivers, and usable drivers. The QEMU IDE PIO
path is marked usable only after a real read/write test on the YaliFS sector;
other devices are only detected. This is discovery, not general hardware support: there
is no PCI interrupt routing, allocator, USB, network, framebuffer, or generic
device-driver framework yet.
