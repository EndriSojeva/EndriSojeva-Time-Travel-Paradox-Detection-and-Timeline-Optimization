"""Measure a scenario outside the shared Streamlit process."""

import os
import pickle
import subprocess
import sys
import tracemalloc
from dataclasses import dataclass
from pathlib import Path
from time import perf_counter
from typing import Callable, TypeVar


T = TypeVar("T")


@dataclass(frozen=True)
class WorkloadMetrics:
    elapsed_seconds: float
    peak_python_bytes: int | None
    peak_resident_bytes: int | None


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

def measure_workload(workload: Callable[[], T], *, timeout: float) -> tuple[T, WorkloadMetrics]:
    """Measure time and RSS from the first call, with a separate traced replay."""
    environment = dict(os.environ, PYTHONPATH=os.pathsep.join(sys.path))
    # The parent serializes its own package callable and parsed scenario objects.
    child = subprocess.run([sys.executable, "-m", "timetravel.measurement"],
                           input=pickle.dumps(workload), capture_output=True, env=environment,
                           check=True, timeout=timeout)
    result, elapsed, python_peak, resident_peak = pickle.loads(child.stdout)
    return result, WorkloadMetrics(elapsed, python_peak, resident_peak)


def _worker() -> None:
    workload = pickle.load(sys.stdin.buffer)
    start = perf_counter()
    result = workload()
    elapsed = perf_counter() - start
    resident_peak = peak_resident_bytes()
    tracemalloc.start()
    try:
        workload()
        _, python_peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    pickle.dump((result, elapsed, python_peak, resident_peak), sys.stdout.buffer)


if __name__ == "__main__":
    _worker()
