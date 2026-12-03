"""Measure a single workload in a fresh process, outside the timed trial."""

import os
import pickle
import subprocess
import sys

from timetravel.measurement import peak_resident_bytes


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
