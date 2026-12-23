"""Windows owner and permission helpers.

TinyTeX cannot run from a path with non-ASCII letters, so for such data folders
setup puts it in %ProgramData%\\TestMation\\<user SID>. Any local user can create
folders in %ProgramData%, so that folder is only used when this user owns it, and
setup creates it with permissions for this user, SYSTEM and Administrators only.
Standard library only (ctypes); Windows only.
"""

from __future__ import annotations

import ctypes
import os
import subprocess
from pathlib import Path

SYSTEM_SID = "S-1-5-18"
ADMINISTRATORS_SID = "S-1-5-32-544"
_TOKEN_QUERY = 0x0008
_TOKEN_USER = 1
_SE_FILE_OBJECT = 1
_OWNER_SECURITY_INFORMATION = 0x1


def current_user_sid() -> str:
    """SID of the user this process runs as, e.g. S-1-5-21-...-1001."""
    from ctypes import wintypes

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    advapi32 = ctypes.WinDLL("advapi32", use_last_error=True)
    kernel32.GetCurrentProcess.restype = wintypes.HANDLE
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    advapi32.OpenProcessToken.argtypes = [wintypes.HANDLE, wintypes.DWORD, ctypes.POINTER(wintypes.HANDLE)]
    advapi32.GetTokenInformation.argtypes = [
        wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(wintypes.DWORD),
    ]
    token = wintypes.HANDLE()
    if not advapi32.OpenProcessToken(kernel32.GetCurrentProcess(), _TOKEN_QUERY, ctypes.byref(token)):
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        size = wintypes.DWORD()
        advapi32.GetTokenInformation(token, _TOKEN_USER, None, 0, ctypes.byref(size))  # asks for the size
        buffer = ctypes.create_string_buffer(size.value)
        if not advapi32.GetTokenInformation(token, _TOKEN_USER, buffer, size, ctypes.byref(size)):
            raise ctypes.WinError(ctypes.get_last_error())
        # TOKEN_USER starts with SID_AND_ATTRIBUTES, whose first field is the SID pointer.
        sid = ctypes.cast(buffer, ctypes.POINTER(ctypes.c_void_p))[0]
        return _sid_to_string(sid)
    finally:
        kernel32.CloseHandle(token)


def owner_sid(path: Path) -> str:
    """SID of the owner of a file or folder."""
    from ctypes import wintypes

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    advapi32 = ctypes.WinDLL("advapi32", use_last_error=True)
    kernel32.LocalFree.argtypes = [ctypes.c_void_p]
    advapi32.GetNamedSecurityInfoW.argtypes = [
        wintypes.LPCWSTR, ctypes.c_int, wintypes.DWORD,
        ctypes.POINTER(ctypes.c_void_p), ctypes.POINTER(ctypes.c_void_p),
        ctypes.POINTER(ctypes.c_void_p), ctypes.POINTER(ctypes.c_void_p), ctypes.POINTER(ctypes.c_void_p),
    ]
    advapi32.GetNamedSecurityInfoW.restype = wintypes.DWORD
    owner = ctypes.c_void_p()
    descriptor = ctypes.c_void_p()
    error = advapi32.GetNamedSecurityInfoW(
        str(path), _SE_FILE_OBJECT, _OWNER_SECURITY_INFORMATION,
        ctypes.byref(owner), None, None, None, ctypes.byref(descriptor),
    )
    if error:
        raise ctypes.WinError(error)
    try:
        return _sid_to_string(owner)
    finally:
        kernel32.LocalFree(descriptor)


def make_private_folder(path: Path) -> None:
    """Create `path` (it must not exist) with access for this user, SYSTEM and
    Administrators only. Raises FileExistsError, or PermissionError if the folder
    cannot be made private or something appeared in it meanwhile."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.mkdir()  # FileExistsError if someone made it first
    icacls = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "icacls.exe"
    full = "(OI)(CI)F"
    result = subprocess.run(
        [str(icacls), str(path), "/inheritance:r", "/grant:r",
         f"*{current_user_sid()}:{full}", f"*{SYSTEM_SID}:{full}", f"*{ADMINISTRATORS_SID}:{full}"],
        capture_output=True, text=True, errors="replace",
    )
    if result.returncode != 0:
        raise PermissionError(result.returncode, (result.stdout + result.stderr).strip(), str(path))
    # Between mkdir and icacls the folder inherited "create files" for every user.
    if any(path.iterdir()):
        raise PermissionError(1, "files appeared in a new private folder", str(path))


def _sid_to_string(sid: ctypes.c_void_p | int) -> str:
    from ctypes import wintypes

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    advapi32 = ctypes.WinDLL("advapi32", use_last_error=True)
    kernel32.LocalFree.argtypes = [ctypes.c_void_p]
    advapi32.ConvertSidToStringSidW.argtypes = [ctypes.c_void_p, ctypes.POINTER(wintypes.LPWSTR)]
    text = wintypes.LPWSTR()
    if not advapi32.ConvertSidToStringSidW(sid, ctypes.byref(text)):
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        return text.value or ""
    finally:
        kernel32.LocalFree(ctypes.cast(text, ctypes.c_void_p))
