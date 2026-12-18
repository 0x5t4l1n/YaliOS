---
description: 'YaliFS is a small fixed-layout filesystem with a root directory, nested directories and text files, limited to 32 nodes.'
---

# YaliFS

YaliFS is a small fixed-layout filesystem in the installed test disk. It has a
root directory, nested directories, and text files. Paths may be absolute or
relative and support `.` and `..` where applicable. It is limited to 32 nodes,
24-byte names, and 256-byte file contents. Its metadata begins at LBA 2048,
leaving the boot image at the start of the disk. The format uses a superblock,
two metadata sectors, and one fixed data sector per node; it has no allocator,
permissions, timestamps, journaling, or crash recovery.
