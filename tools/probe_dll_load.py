#!/usr/bin/env python3
"""Load the mod into a suspended Elden Ring process, then terminate the process.

This isolates DLL_PROCESS_ATTACH against the real game image without allowing the
game's main thread to run. It does not modify the game installation.
"""

from __future__ import annotations

import argparse
import ctypes
from ctypes import wintypes
from pathlib import Path


CREATE_SUSPENDED = 0x00000004
CREATE_NO_WINDOW = 0x08000000
MEM_COMMIT = 0x00001000
MEM_RESERVE = 0x00002000
PAGE_READWRITE = 0x04
WAIT_OBJECT_0 = 0
WAIT_TIMEOUT = 0x102
STILL_ACTIVE = 259


class STARTUPINFOW(ctypes.Structure):
    _fields_ = [
        ("cb", wintypes.DWORD),
        ("lpReserved", wintypes.LPWSTR),
        ("lpDesktop", wintypes.LPWSTR),
        ("lpTitle", wintypes.LPWSTR),
        ("dwX", wintypes.DWORD),
        ("dwY", wintypes.DWORD),
        ("dwXSize", wintypes.DWORD),
        ("dwYSize", wintypes.DWORD),
        ("dwXCountChars", wintypes.DWORD),
        ("dwYCountChars", wintypes.DWORD),
        ("dwFillAttribute", wintypes.DWORD),
        ("dwFlags", wintypes.DWORD),
        ("wShowWindow", wintypes.WORD),
        ("cbReserved2", wintypes.WORD),
        ("lpReserved2", ctypes.POINTER(ctypes.c_ubyte)),
        ("hStdInput", wintypes.HANDLE),
        ("hStdOutput", wintypes.HANDLE),
        ("hStdError", wintypes.HANDLE),
    ]


class PROCESS_INFORMATION(ctypes.Structure):
    _fields_ = [
        ("hProcess", wintypes.HANDLE),
        ("hThread", wintypes.HANDLE),
        ("dwProcessId", wintypes.DWORD),
        ("dwThreadId", wintypes.DWORD),
    ]


def checked(result: object, operation: str) -> object:
    if not result:
        raise ctypes.WinError(ctypes.get_last_error(), operation)
    return result


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--exe", required=True, type=Path)
    parser.add_argument("--dll", required=True, type=Path)
    parser.add_argument("--timeout-ms", type=int, default=15_000)
    args = parser.parse_args()

    exe = args.exe.resolve(strict=True)
    dll = args.dll.resolve(strict=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

    kernel32.CreateProcessW.argtypes = [
        wintypes.LPCWSTR,
        wintypes.LPWSTR,
        wintypes.LPVOID,
        wintypes.LPVOID,
        wintypes.BOOL,
        wintypes.DWORD,
        wintypes.LPVOID,
        wintypes.LPCWSTR,
        ctypes.POINTER(STARTUPINFOW),
        ctypes.POINTER(PROCESS_INFORMATION),
    ]
    kernel32.CreateProcessW.restype = wintypes.BOOL
    kernel32.VirtualAllocEx.argtypes = [
        wintypes.HANDLE,
        wintypes.LPVOID,
        ctypes.c_size_t,
        wintypes.DWORD,
        wintypes.DWORD,
    ]
    kernel32.VirtualAllocEx.restype = wintypes.LPVOID
    kernel32.WriteProcessMemory.argtypes = [
        wintypes.HANDLE,
        wintypes.LPVOID,
        wintypes.LPCVOID,
        ctypes.c_size_t,
        ctypes.POINTER(ctypes.c_size_t),
    ]
    kernel32.WriteProcessMemory.restype = wintypes.BOOL
    kernel32.GetModuleHandleW.argtypes = [wintypes.LPCWSTR]
    kernel32.GetModuleHandleW.restype = wintypes.HMODULE
    kernel32.GetProcAddress.argtypes = [wintypes.HMODULE, wintypes.LPCSTR]
    kernel32.GetProcAddress.restype = wintypes.LPVOID
    kernel32.CreateRemoteThread.argtypes = [
        wintypes.HANDLE,
        wintypes.LPVOID,
        ctypes.c_size_t,
        wintypes.LPVOID,
        wintypes.LPVOID,
        wintypes.DWORD,
        ctypes.POINTER(wintypes.DWORD),
    ]
    kernel32.CreateRemoteThread.restype = wintypes.HANDLE

    startup = STARTUPINFOW(cb=ctypes.sizeof(STARTUPINFOW))
    process = PROCESS_INFORMATION()
    command_line = ctypes.create_unicode_buffer(f'"{exe}"')
    created = kernel32.CreateProcessW(
        str(exe),
        command_line,
        None,
        None,
        False,
        CREATE_SUSPENDED | CREATE_NO_WINDOW,
        None,
        str(exe.parent),
        ctypes.byref(startup),
        ctypes.byref(process),
    )
    checked(created, "CreateProcessW")

    remote_thread = None
    try:
        dll_utf16 = (str(dll) + "\0").encode("utf-16-le")
        remote_path = checked(
            kernel32.VirtualAllocEx(
                process.hProcess,
                None,
                len(dll_utf16),
                MEM_COMMIT | MEM_RESERVE,
                PAGE_READWRITE,
            ),
            "VirtualAllocEx",
        )
        written = ctypes.c_size_t()
        checked(
            kernel32.WriteProcessMemory(
                process.hProcess,
                remote_path,
                dll_utf16,
                len(dll_utf16),
                ctypes.byref(written),
            ),
            "WriteProcessMemory",
        )
        if written.value != len(dll_utf16):
            raise RuntimeError(f"partial DLL path write: {written.value}/{len(dll_utf16)}")

        kernel32_module = checked(
            kernel32.GetModuleHandleW("kernel32.dll"), "GetModuleHandleW"
        )
        load_library = checked(
            kernel32.GetProcAddress(kernel32_module, b"LoadLibraryW"),
            "GetProcAddress(LoadLibraryW)",
        )
        remote_thread = checked(
            kernel32.CreateRemoteThread(
                process.hProcess,
                None,
                0,
                load_library,
                remote_path,
                0,
                None,
            ),
            "CreateRemoteThread",
        )

        wait_result = kernel32.WaitForSingleObject(remote_thread, args.timeout_ms)
        if wait_result == WAIT_TIMEOUT:
            print("RESULT: FAIL (LoadLibraryW timed out during DLL_PROCESS_ATTACH)")
            return 1
        if wait_result != WAIT_OBJECT_0:
            raise ctypes.WinError(ctypes.get_last_error(), "WaitForSingleObject")

        thread_exit = wintypes.DWORD()
        checked(
            kernel32.GetExitCodeThread(remote_thread, ctypes.byref(thread_exit)),
            "GetExitCodeThread",
        )
        process_exit = wintypes.DWORD()
        checked(
            kernel32.GetExitCodeProcess(process.hProcess, ctypes.byref(process_exit)),
            "GetExitCodeProcess",
        )

        if process_exit.value != STILL_ACTIVE:
            print(
                "RESULT: FAIL "
                f"(game process exited during DLL_PROCESS_ATTACH, code=0x{process_exit.value:08X})"
            )
            return 1
        if thread_exit.value == 0:
            print("RESULT: FAIL (LoadLibraryW returned NULL)")
            return 1

        print(
            "RESULT: PASS "
            f"(DLL_PROCESS_ATTACH completed in suspended game process {process.dwProcessId})"
        )
        return 0
    finally:
        kernel32.TerminateProcess(process.hProcess, 0)
        kernel32.WaitForSingleObject(process.hProcess, 5_000)
        if remote_thread:
            kernel32.CloseHandle(remote_thread)
        kernel32.CloseHandle(process.hThread)
        kernel32.CloseHandle(process.hProcess)


if __name__ == "__main__":
    raise SystemExit(main())
