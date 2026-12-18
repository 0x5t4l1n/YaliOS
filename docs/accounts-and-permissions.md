---
description: 'How YaliOS creates root and user accounts, stores salted SHA-256 password hashes, and enforces Unix-style permissions.'
---

# Accounts and permissions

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
