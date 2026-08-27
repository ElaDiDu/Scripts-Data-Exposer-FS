#!/usr/bin/env python3
"""Check that every runtime AOB used by the DLL resolves in an Elden Ring EXE.

The checker deliberately mirrors the launch-time signature scan in game/AOBScan.h.
It never executes or modifies the game binary.
"""

from __future__ import annotations

import argparse
import hashlib
import re
import struct
import sys
from dataclasses import dataclass
from pathlib import Path


PATTERN_DEFINITION_RE = re.compile(
    r'const\s+char\s*\*\s*(\w+AOB)\s*=\s*"([^"]+)"\s*;'
)
REGISTERED_PATTERN_RE = re.compile(
    r'RegisterAddress\([^;]*?\b(\w+AOB)\b[^;]*?\);'
)
LEGACY_WORLD_CHR_MAN_RVA = 0x3D65F88


@dataclass(frozen=True)
class Section:
    name: str
    virtual_address: int
    data: bytes


def read_pe_section(exe_path: Path, wanted_name: str) -> Section:
    image = exe_path.read_bytes()
    if image[:2] != b"MZ":
        raise ValueError(f"{exe_path} is not a PE image (missing MZ header)")

    pe_offset = struct.unpack_from("<I", image, 0x3C)[0]
    if image[pe_offset : pe_offset + 4] != b"PE\0\0":
        raise ValueError(f"{exe_path} is not a PE image (missing PE header)")

    coff_offset = pe_offset + 4
    section_count = struct.unpack_from("<H", image, coff_offset + 2)[0]
    optional_header_size = struct.unpack_from("<H", image, coff_offset + 16)[0]
    section_table = coff_offset + 20 + optional_header_size

    for index in range(section_count):
        offset = section_table + index * 40
        raw_name = image[offset : offset + 8].split(b"\0", 1)[0]
        name = raw_name.decode("ascii", errors="replace")
        virtual_address = struct.unpack_from("<I", image, offset + 12)[0]
        raw_size = struct.unpack_from("<I", image, offset + 16)[0]
        raw_offset = struct.unpack_from("<I", image, offset + 20)[0]
        if name == wanted_name:
            return Section(name, virtual_address, image[raw_offset : raw_offset + raw_size])

    raise ValueError(f"PE section {wanted_name!r} was not found in {exe_path}")


def parse_pattern(pattern_text: str) -> tuple[int | None, ...]:
    tokens: list[int | None] = []
    for token in pattern_text.split():
        if token in {"?", "??"}:
            tokens.append(None)
        else:
            tokens.append(int(token, 16))
    return tuple(tokens)


def longest_literal_run(pattern: tuple[int | None, ...]) -> tuple[int, bytes]:
    best_start = 0
    best = b""
    run_start = 0
    run = bytearray()
    for index, value in enumerate((*pattern, None)):
        if value is not None:
            if not run:
                run_start = index
            run.append(value)
        else:
            if len(run) > len(best):
                best_start = run_start
                best = bytes(run)
            run.clear()
    return best_start, best


def find_matches(data: bytes, pattern: tuple[int | None, ...]) -> list[int]:
    literal_offset, literal = longest_literal_run(pattern)
    if not literal:
        return []

    matches: list[int] = []
    search_from = 0
    while True:
        literal_match = data.find(literal, search_from)
        if literal_match < 0:
            break
        candidate = literal_match - literal_offset
        if candidate >= 0 and candidate + len(pattern) <= len(data):
            if all(expected is None or data[candidate + i] == expected
                   for i, expected in enumerate(pattern)):
                matches.append(candidate)
        search_from = literal_match + 1
    return matches


def load_runtime_patterns(header_path: Path) -> list[tuple[str, str]]:
    source = header_path.read_text(encoding="utf-8")
    active_source = re.sub(r"//.*", "", source)
    definitions = dict(PATTERN_DEFINITION_RE.findall(active_source))
    registered_names = REGISTERED_PATTERN_RE.findall(active_source)
    missing = sorted(set(registered_names) - definitions.keys())
    if missing:
        raise ValueError(f"registered AOB definitions not found: {', '.join(missing)}")
    return [(name, definitions[name]) for name in dict.fromkeys(registered_names)]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--exe", required=True, type=Path, help="path to eldenring.exe")
    parser.add_argument(
        "--header",
        type=Path,
        default=Path(__file__).resolve().parents[1] / "game" / "AOBScan.h",
        help="AOBScan.h to validate (defaults to this checkout)",
    )
    parser.add_argument(
        "--lua",
        type=Path,
        default=Path(__file__).resolve().parents[1] / "NewHksInfo.lua",
        help="HKS API example to validate (defaults to this checkout)",
    )
    args = parser.parse_args()

    try:
        section = read_pe_section(args.exe, ".text")
        patterns = load_runtime_patterns(args.header)
    except (OSError, ValueError, struct.error) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 2

    digest = hashlib.sha256(args.exe.read_bytes()).hexdigest()
    print(f"EXE: {args.exe}")
    print(f"SHA256: {digest}")
    print(f".text: RVA 0x{section.virtual_address:X}, {len(section.data)} bytes")

    failures = 0
    for name, pattern_text in patterns:
        matches = find_matches(section.data, parse_pattern(pattern_text))
        rvas = [section.virtual_address + offset for offset in matches]
        # This call-site pattern intentionally appears twice in supported game
        # builds. Both wrappers call the same target, so AOBScanCodeCall is
        # deterministic even though the wrapper signature itself is repeated.
        if name == "getHkbChrFromHksAOB" and matches:
            call_targets = {
                rva + 18 + struct.unpack_from(
                    "<i", section.data, rva - section.virtual_address + 14
                )[0]
                for rva in rvas
            }
            valid = len(call_targets) == 1
        else:
            valid = len(matches) == 1
        verdict = "PASS" if valid else "FAIL"
        if verdict == "FAIL":
            failures += 1
        locations = ", ".join(f"0x{rva:X}" for rva in rvas) if rvas else "none"
        print(f"{verdict:4} {name:30} matches={len(matches):2} RVA={locations}")

    try:
        lua_source = args.lua.read_text(encoding="utf-8")
    except OSError as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 2

    legacy_literal = re.compile(r"0x0*3d65f88\b", re.IGNORECASE)
    has_dynamic_base = bool(
        re.search(r"^WORLD_CHR_MAN_BASE\s*=\s*3\s*$", lua_source, re.MULTILINE)
    )
    hks_compatible = not legacy_literal.search(lua_source) and has_dynamic_base
    print(
        f"{'PASS' if hks_compatible else 'FAIL':4} HKS WorldChrMan base             "
        f"legacy=0x{LEGACY_WORLD_CHR_MAN_RVA:X} dynamic_base={'yes' if has_dynamic_base else 'no'}"
    )
    if not hks_compatible:
        failures += 1

    print(f"RESULT: {'FAIL' if failures else 'PASS'} ({failures} compatibility failures)")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
