"""Loopback-only MT5 process discovery and worker supervisor (read-only).

This service deliberately has no order placement/modify/close endpoints. It watches
for terminals already opened by the user and starts one isolated Python worker per
terminal executable. Runtime: Windows only, with the official MetaTrader5 package.
"""

from __future__ import annotations

import asyncio
import contextlib
import os
import subprocess
import sys
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI
from fastapi.middleware.trustedhost import TrustedHostMiddleware

from .protocol import read_json, terminal_key, write_json_atomic

POLL_SECONDS = 2
PROJECT_ROOT = Path(__file__).resolve().parents[2]
STATUS_ROOT = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "Nexus" / "mt5-bridge" / "status"


def _running_mt5_terminals() -> list[dict[str, Any]]:
    """Return running MT5 process paths using Win32 APIs; never launches a terminal."""
    if os.name != "nt":
        return []
    import ctypes
    from ctypes import wintypes

    TH32CS_SNAPPROCESS = 0x00000002
    PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
    INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value

    class PROCESSENTRY32W(ctypes.Structure):
        _fields_ = [
            ("dwSize", wintypes.DWORD),
            ("cntUsage", wintypes.DWORD),
            ("th32ProcessID", wintypes.DWORD),
            ("th32DefaultHeapID", ctypes.c_size_t),
            ("th32ModuleID", wintypes.DWORD),
            ("cntThreads", wintypes.DWORD),
            ("th32ParentProcessID", wintypes.DWORD),
            ("pcPriClassBase", wintypes.LONG),
            ("dwFlags", wintypes.DWORD),
            ("szExeFile", wintypes.WCHAR * 260),
        ]

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
    kernel32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    kernel32.Process32FirstW.argtypes = [wintypes.HANDLE, ctypes.POINTER(PROCESSENTRY32W)]
    kernel32.Process32FirstW.restype = wintypes.BOOL
    kernel32.Process32NextW.argtypes = [wintypes.HANDLE, ctypes.POINTER(PROCESSENTRY32W)]
    kernel32.Process32NextW.restype = wintypes.BOOL
    kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel32.OpenProcess.restype = wintypes.HANDLE
    kernel32.QueryFullProcessImageNameW.argtypes = [
        wintypes.HANDLE,
        wintypes.DWORD,
        wintypes.LPWSTR,
        ctypes.POINTER(wintypes.DWORD),
    ]
    kernel32.QueryFullProcessImageNameW.restype = wintypes.BOOL
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel32.CloseHandle.restype = wintypes.BOOL
    snapshot = kernel32.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
    if snapshot == INVALID_HANDLE_VALUE:
        return []
    results: dict[str, dict[str, Any]] = {}
    try:
        entry = PROCESSENTRY32W()
        entry.dwSize = ctypes.sizeof(PROCESSENTRY32W)
        has_entry = kernel32.Process32FirstW(snapshot, ctypes.byref(entry))
        while has_entry:
            exe_name = str(entry.szExeFile).casefold()
            if exe_name in {"terminal64.exe", "terminal.exe"}:
                process = kernel32.OpenProcess(
                    PROCESS_QUERY_LIMITED_INFORMATION, False, entry.th32ProcessID
                )
                if process:
                    try:
                        buffer = ctypes.create_unicode_buffer(32768)
                        length = wintypes.DWORD(len(buffer))
                        if kernel32.QueryFullProcessImageNameW(
                            process, 0, buffer, ctypes.byref(length)
                        ):
                            path = buffer.value[: length.value]
                            key = terminal_key(path)
                            results[key] = {"terminal_id": key, "executable_path": path}
                    finally:
                        kernel32.CloseHandle(process)
            has_entry = kernel32.Process32NextW(snapshot, ctypes.byref(entry))
    finally:
        kernel32.CloseHandle(snapshot)
    return list(results.values())


class WorkerSupervisor:
    def __init__(self) -> None:
        self.processes: dict[str, subprocess.Popen[bytes]] = {}
        self.terminals: dict[str, dict[str, Any]] = {}
        self._stop = asyncio.Event()

    async def run(self) -> None:
        STATUS_ROOT.mkdir(parents=True, exist_ok=True)
        while not self._stop.is_set():
            found = {str(x["terminal_id"]): x for x in _running_mt5_terminals()}
            self.terminals = found
            for key in list(self.processes):
                proc = self.processes[key]
                if key not in found:
                    await self._stop_worker(key)
                    self._write_disconnected(key, "TERMINAL_CLOSED")
                elif proc.poll() is not None:
                    self.processes.pop(key, None)
                    self._start_worker(key, found[key])
            for key, terminal in found.items():
                if key not in self.processes:
                    self._start_worker(key, terminal)
            try:
                await asyncio.wait_for(self._stop.wait(), timeout=POLL_SECONDS)
            except TimeoutError:
                pass

    def _start_worker(self, key: str, terminal: dict[str, Any]) -> None:
        if os.name != "nt":
            return
        command = [
            sys.executable,
            "-m",
            "tools.mt5_local_bridge.worker",
            "--terminal-path",
            str(terminal["executable_path"]),
            "--terminal-id",
            key,
        ]
        creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        try:
            self.processes[key] = subprocess.Popen(
                command,
                cwd=PROJECT_ROOT,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=creationflags,
            )
        except OSError:
            self._write_disconnected(key, "WORKER_START_FAILED")

    async def _stop_worker(self, key: str) -> None:
        proc = self.processes.pop(key, None)
        if proc is None or proc.poll() is not None:
            return
        proc.terminate()
        try:
            await asyncio.wait_for(asyncio.to_thread(proc.wait, 4), timeout=5)
        except (TimeoutError, subprocess.TimeoutExpired):
            proc.kill()
            with contextlib.suppress(Exception):
                await asyncio.to_thread(proc.wait, 2)

    def _write_disconnected(self, key: str, state: str) -> None:
        write_json_atomic(
            STATUS_ROOT / f"{key}.json",
            {"terminal_id": key, "state": state, "mode": "UNKNOWN", "heartbeat_epoch": 0},
        )

    def snapshots(self) -> list[dict[str, Any]]:
        snapshots: list[dict[str, Any]] = []
        keys = set(self.terminals) | set(self.processes)
        for key in sorted(keys):
            snapshot = read_json(STATUS_ROOT / f"{key}.json") or {
                "terminal_id": key,
                "state": "DISCOVERED_WAITING_FOR_WORKER",
                "mode": "UNKNOWN",
            }
            snapshot["worker_running"] = (
                key in self.processes and self.processes[key].poll() is None
            )
            snapshots.append(snapshot)
        return snapshots

    async def shutdown(self) -> None:
        self._stop.set()
        for key in list(self.processes):
            await self._stop_worker(key)


supervisor = WorkerSupervisor()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    task = asyncio.create_task(supervisor.run(), name="mt5-terminal-supervisor")
    try:
        yield
    finally:
        await supervisor.shutdown()
        task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await task


app = FastAPI(title="Nexus Local MT5 Bridge", version="0.1.0", lifespan=lifespan)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])


@app.get("/health")
def health() -> dict[str, Any]:
    return {
        "service": "nexus-mt5-local-bridge",
        "read_only": True,
        "platform_supported": os.name == "nt",
        "terminal_count": len(supervisor.terminals),
        "worker_count": sum(1 for p in supervisor.processes.values() if p.poll() is None),
        "poll_seconds": POLL_SECONDS,
        "trading_enabled": False,
    }


@app.get("/api/bridge/terminals")
def terminals() -> dict[str, Any]:
    """Sanitized, read-only account/terminal snapshots. Never returns credentials."""
    return {"terminals": supervisor.snapshots(), "trading_enabled": False}


def main() -> None:
    import uvicorn

    # Loopback only: never expose the local terminal/account inventory to a LAN/VPS.
    uvicorn.run(
        "tools.mt5_local_bridge.bridge:app", host="127.0.0.1", port=8765, log_level="warning"
    )


if __name__ == "__main__":
    main()
