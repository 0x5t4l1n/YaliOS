#!/usr/bin/env python3
"""Portable Linux QEMU boot, YaliFS persistence, and permission test suite."""

import argparse
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

DISK_SIZE_BYTES = 64 * 1024 * 1024  # 64 MiB
BOOT_TIMEOUT_SECS = 20.0
CMD_WAIT_SECS = 0.8


def find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def read_available(sock: socket.socket, timeout: float = 0.25) -> str:
    sock.settimeout(timeout)
    chunks: list[bytes] = []
    while True:
        try:
            data = sock.recv(32768)
            if not data:
                break
            chunks.append(data)
            sock.settimeout(0.05)
        except (socket.timeout, BlockingIOError):
            break
    return b"".join(chunks).decode("ascii", errors="replace")


def read_until(sock: socket.socket, markers: tuple[str, ...], timeout: float) -> str:
    deadline = time.monotonic() + timeout
    output = ""
    while time.monotonic() < deadline:
        chunk = read_available(sock, timeout=0.2)
        if chunk:
            output += chunk
            if any(marker in output for marker in markers):
                return output
        else:
            time.sleep(0.05)
    return output


def send_command(sock: socket.socket, command: str) -> str:
    for ch in command.encode("ascii"):
        sock.sendall(bytes([ch]))
        if len(command) > 8:
            time.sleep(0.005)
    sock.sendall(b"\r\n")
    time.sleep(CMD_WAIT_SECS)
    return read_available(sock, timeout=0.3)


def run_qemu_session(disk_path: Path, commands: list[str], wait_markers: tuple[str, ...]) -> str:
    port = find_free_port()
    proc = subprocess.Popen(
        [
            "qemu-system-x86_64",
            "-machine",
            "pc",
            "-cpu",
            "qemu64",
            "-m",
            "128M",
            "-boot",
            "order=c",
            "-drive",
            f"format=raw,file={disk_path}",
            "-serial",
            f"tcp:127.0.0.1:{port},server=on,wait=on",
            "-display",
            "none",
            "-no-reboot",
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
    )

    sock: socket.socket | None = None
    try:
        connect_deadline = time.monotonic() + 10.0
        while time.monotonic() < connect_deadline:
            if proc.poll() is not None:
                stderr = proc.stderr.read().decode("utf-8", errors="replace") if proc.stderr else ""
                raise RuntimeError(f"QEMU exited early (code {proc.returncode}): {stderr}")
            try:
                sock = socket.create_connection(("127.0.0.1", port), timeout=1.0)
                break
            except OSError:
                time.sleep(0.1)

        if sock is None:
            raise TimeoutError("Timed out connecting to QEMU serial console.")

        output = read_until(sock, wait_markers, timeout=BOOT_TIMEOUT_SECS)
        for cmd in commands:
            output += send_command(sock, cmd)
        return output
    finally:
        if sock is not None:
            try:
                sock.close()
            except OSError:
                pass
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=3.0)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=3.0)


def create_disposable_disk(bootimage_path: Path, disk_path: Path) -> None:
    with open(disk_path, "wb") as dst:
        dst.truncate(DISK_SIZE_BYTES)
        with open(bootimage_path, "rb") as src:
            shutil.copyfileobj(src, dst)


def assert_contains(haystack: str, needle: str, context: str) -> None:
    if needle not in haystack:
        raise AssertionError(f"[{context}] Expected {needle!r} in serial output:\n{haystack}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Run YaliOS QEMU boot and persistence tests.")
    parser.add_argument(
        "--bootimage",
        type=Path,
        default=Path("target/x86_64-yali/release/bootimage-yali_os.bin"),
        help="Path to bootimage-yali_os.bin",
    )
    args = parser.parse_args()

    bootimage_path = args.bootimage.resolve()
    if not bootimage_path.is_file():
        print(f"ERROR: Bootimage not found at {bootimage_path}", file=sys.stderr)
        return 1

    root_password = os.environ.get("YALIOS_TEST_ROOT_PW", "Root@123")
    user_password = os.environ.get("YALIOS_TEST_USER_PW", "useruser")

    with tempfile.TemporaryDirectory(prefix="yalios-test-") as tmpdir:
        disk_path = Path(tmpdir) / "yali-os-test.img"
        create_disposable_disk(bootimage_path, disk_path)

        print("First boot: verifying boot banner, formatting YaliFS, setting up users, writing file...")
        first_output = run_qemu_session(
            disk_path,
            [
                "format /dev/yali-test",
                "setup-users",
                root_password,
                user_password,
                "whoami",
                "mkdir /install-test",
                "write /install-test/installed.txt persistent-install",
            ],
            wait_markers=("yali:/>",),
        )
        print(first_output)

        assert_contains(first_output, "YaliOS 0.1", "first-boot")
        assert_contains(first_output, "Kernel online", "first-boot")
        assert_contains(first_output, "yali:/>", "first-boot")
        assert_contains(first_output, "accounts created; logged in as root", "first-boot")
        assert_contains(first_output, "root", "first-boot")

        print("Second boot: verifying login, permissions, and YaliFS persistence across reboot...")
        second_output = run_qemu_session(
            disk_path,
            [
                "user",
                user_password,
                "whoami",
                "id",
                "write /install-test/installed.txt denied",
                "write /home/user/note user-data",
                "cat /home/user/note",
                "cat /install-test/installed.txt",
                "ls /",
            ],
            wait_markers=("login:",),
        )
        print(second_output)

        assert_contains(second_output, "YaliOS 0.1", "second-boot")
        assert_contains(second_output, "Kernel online", "second-boot")
        assert_contains(second_output, "login successful", "second-boot")
        assert_contains(second_output, "yali:/>", "second-boot")
        assert_contains(second_output, "user", "second-boot")
        assert_contains(second_output, "uid=1000", "second-boot")
        assert_contains(second_output, "permission denied", "second-boot")
        assert_contains(second_output, "user-data", "second-boot")
        assert_contains(second_output, "persistent-install", "second-boot")
        assert_contains(second_output, "d install-test", "second-boot")

    print("PASS: YaliOS booted, enforced permissions, and persisted YaliFS across reboot.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
