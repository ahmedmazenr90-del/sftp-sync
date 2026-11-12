"""Reject Windows executables declaring a minimum OS newer than Server 2012 R2.

PE header validation is a necessary check, not a sufficient runtime compatibility test.
No external dependencies; run with the bundled build Python.
"""
from pathlib import Path
import struct
import sys

MIN_TARGET = (6, 3)
SUFFIXES = {".exe", ".dll", ".pyd"}
# These are OS-provided API-set/UCRT compatibility forwarders. Their Windows 10
# PE header version alone does not establish a Windows 10 OS requirement.
# Verify the Universal CRT update and API availability on the target machine.
OS_FORWARDER_NAMES = {"ucrtbase.dll"}
OS_FORWARDER_PREFIXES = ("api-ms-win-", "ext-ms-win-")


def pe_minimums(path: Path):
    with path.open("rb") as f:
        if f.read(2) != b"MZ":
            raise ValueError(f"{path}: invalid DOS executable signature")
        f.seek(0x3C)
        (pe_offset,) = struct.unpack("<I", f.read(4))
        f.seek(pe_offset)
        if f.read(4) != b"PE\x00\x00":
            raise ValueError(f"{path}: invalid PE executable signature")
        coff = f.read(20)
        if len(coff) != 20:
            raise ValueError(f"{path}: truncated COFF header")
        optional_size = struct.unpack_from("<H", coff, 16)[0]
        optional = f.read(optional_size)
        if len(optional) < 56:
            raise ValueError(f"{path}: truncated PE optional header")
        magic = struct.unpack_from("<H", optional)[0]
        if magic not in (0x10B, 0x20B):
            raise ValueError(f"{path}: unsupported PE optional header")
        # These offsets are identical for PE32 and PE32+.
        os_version = struct.unpack_from("<HH", optional, 40)
        subsystem_version = struct.unpack_from("<HH", optional, 48)
        return os_version, subsystem_version


def check(root: Path):
    if not root.is_dir():
        raise ValueError(f"Compiled application folder not found: {root}")
    candidates = sorted(p for p in root.rglob("*") if p.is_file() and p.suffix.lower() in SUFFIXES)
    if not candidates:
        raise ValueError(f"No compiled Windows binaries found under {root}")
    failures = []
    forwarders = []
    for path in candidates:
        os_version, subsystem_version = pe_minimums(path)
        if path.name.lower() in OS_FORWARDER_NAMES or path.name.lower().startswith(OS_FORWARDER_PREFIXES):
            forwarders.append((path, os_version, subsystem_version))
            continue
        if os_version > MIN_TARGET or subsystem_version > MIN_TARGET:
            failures.append(
                f"{path}: declared OS {os_version[0]}.{os_version[1]}, "
                f"subsystem {subsystem_version[0]}.{subsystem_version[1]}"
            )
    if failures:
        raise ValueError(
            "Windows Server 2012 R2 (NT 6.3) incompatible PE headers:\n"
            + "\n".join(failures)
        )
    print(f"PASS: {len(candidates) - len(forwarders)} PE files declare OS/subsystem versions <= 6.3.")
    print(f"INFO: {len(forwarders)} OS API-set/UCRT forwarder files excluded from header-only minimum check.")
    print("On Server 2012 R2 confirm KB2919355 and KB2999226 (Universal CRT) are present.")
    print("NOTE: Validate native APIs, service and SFTP on actual Server 2012 R2 before release.")


if __name__ == "__main__":
    try:
        check(Path(sys.argv[1] if len(sys.argv) > 1 else "dist/SftpSync"))
    except (ValueError, OSError, struct.error) as exc:
        print(f"Legacy OS compatibility check failed: {exc}", file=sys.stderr)
        sys.exit(1)
