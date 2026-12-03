"""Measure a single workload in a fresh process, outside the timed trial."""

import os
import pickle
import subprocess
import sys
from pathlib import Path


def peak_resident_bytes() -> int | None:
    if sys.platform.startswith("linux"):
        try:
            for line in Path("/proc/self/status").read_text(encoding="ascii").splitlines():
                if line.startswith("VmHWM:"):
                    return int(line.split()[1]) * 1024
        except OSError:
            return None
    if sys.platform == "win32":
        import ctypes
        from ctypes import wintypes

        class ProcessMemoryCounters(ctypes.Structure):
            _fields_ = [
                ("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD),
                ("PeakWorkingSetSize", ctypes.c_size_t), ("WorkingSetSize", ctypes.c_size_t),
                ("QuotaPeakPagedPoolUsage", ctypes.c_size_t), ("QuotaPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t), ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t),
            ]

        kernel = ctypes.WinDLL("kernel32")
        kernel.GetCurrentProcess.restype = wintypes.HANDLE
        query = kernel.K32GetProcessMemoryInfo
        query.argtypes = (wintypes.HANDLE, ctypes.POINTER(ProcessMemoryCounters), wintypes.DWORD)
        query.restype = wintypes.BOOL
        counters = ProcessMemoryCounters()
        counters.cb = ctypes.sizeof(counters)
        if query(kernel.GetCurrentProcess(), ctypes.byref(counters), counters.cb):
            return counters.PeakWorkingSetSize
    return None


def measure_peak(call) -> int | None:
    """Return the worker's lifetime resident peak, including startup and input."""
    if not (sys.platform.startswith("linux") or sys.platform == "win32"):
        return None
    # Only this benchmark's own callables and data travel over the private pipe.
    # Notebook kernels may add a snapshot and its installed package to sys.path.
    environment = dict(os.environ, PYTHONPATH=os.pathsep.join(sys.path))
    worker = subprocess.run([sys.executable, "-m", "experiments.process_memory"],
                            input=pickle.dumps(call), stdout=subprocess.PIPE, env=environment, check=True)
    return int(worker.stdout) if worker.stdout.strip() else None


if __name__ == "__main__":
    workload = pickle.load(sys.stdin.buffer)
    result = workload()
    peak = peak_resident_bytes()
    if peak is not None:
        print(peak)
