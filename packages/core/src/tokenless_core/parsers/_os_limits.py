"""Limits that the operating system enforces on a worker process.

Linux and macOS: the worker lowers its own resource limits before it opens the PDF. They are hard
limits, which an ordinary process cannot raise again.
Windows: the parent puts the worker into a job object before it lets the worker continue.
"""

from __future__ import annotations

import math
import sys
from collections.abc import Iterator
from contextlib import contextmanager

if sys.platform == "win32":
    import ctypes
    from ctypes import wintypes

    _ACTIVE_PROCESS = 0x0008
    _PROCESS_MEMORY = 0x0100
    _DIE_ON_UNHANDLED_EXCEPTION = 0x0400
    _KILL_ON_JOB_CLOSE = 0x2000
    _EXTENDED_LIMIT_INFORMATION = 9
    _PROCESS_TERMINATE = 0x0001
    _PROCESS_SET_QUOTA = 0x0100

    class _BasicLimits(ctypes.Structure):
        _fields_ = (
            ("PerProcessUserTimeLimit", ctypes.c_int64),
            ("PerJobUserTimeLimit", ctypes.c_int64),
            ("LimitFlags", wintypes.DWORD),
            ("MinimumWorkingSetSize", ctypes.c_size_t),
            ("MaximumWorkingSetSize", ctypes.c_size_t),
            ("ActiveProcessLimit", wintypes.DWORD),
            ("Affinity", ctypes.c_size_t),
            ("PriorityClass", wintypes.DWORD),
            ("SchedulingClass", wintypes.DWORD),
        )

    class _ExtendedLimits(ctypes.Structure):
        _fields_ = (
            ("BasicLimitInformation", _BasicLimits),
            ("IoInfo", ctypes.c_uint64 * 6),
            ("ProcessMemoryLimit", ctypes.c_size_t),
            ("JobMemoryLimit", ctypes.c_size_t),
            ("PeakProcessMemoryUsed", ctypes.c_size_t),
            ("PeakJobMemoryUsed", ctypes.c_size_t),
        )

    _kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    _kernel32.CreateJobObjectW.argtypes = (wintypes.LPVOID, wintypes.LPCWSTR)
    _kernel32.CreateJobObjectW.restype = wintypes.HANDLE
    _kernel32.SetInformationJobObject.argtypes = (
        wintypes.HANDLE,
        ctypes.c_int,
        wintypes.LPVOID,
        wintypes.DWORD,
    )
    _kernel32.SetInformationJobObject.restype = wintypes.BOOL
    _kernel32.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
    _kernel32.OpenProcess.restype = wintypes.HANDLE
    _kernel32.AssignProcessToJobObject.argtypes = (wintypes.HANDLE, wintypes.HANDLE)
    _kernel32.AssignProcessToJobObject.restype = wintypes.BOOL
    _kernel32.CloseHandle.argtypes = (wintypes.HANDLE,)
    _kernel32.CloseHandle.restype = wintypes.BOOL

    @contextmanager
    def confined(pid: int, memory_bytes: int) -> Iterator[None]:
        """Limit the process while the context is open. It is killed if this process ends.

        Raises OSError if Windows refuses, so that no PDF is read without limits.
        """
        job = _checked(_kernel32.CreateJobObjectW(None, None))
        try:
            limits = _ExtendedLimits()
            limits.BasicLimitInformation.LimitFlags = (
                _ACTIVE_PROCESS | _PROCESS_MEMORY | _DIE_ON_UNHANDLED_EXCEPTION | _KILL_ON_JOB_CLOSE
            )
            limits.BasicLimitInformation.ActiveProcessLimit = 1
            limits.ProcessMemoryLimit = memory_bytes
            _checked(
                _kernel32.SetInformationJobObject(
                    job, _EXTENDED_LIMIT_INFORMATION, ctypes.byref(limits), ctypes.sizeof(limits)
                )
            )
            process = _checked(
                _kernel32.OpenProcess(_PROCESS_TERMINATE | _PROCESS_SET_QUOTA, False, pid)
            )
            try:
                _checked(_kernel32.AssignProcessToJobObject(job, process))
            finally:
                _kernel32.CloseHandle(process)
            yield
        finally:
            _kernel32.CloseHandle(job)

    def _checked(result: int | None) -> int:
        if not result:
            raise ctypes.WinError(ctypes.get_last_error())
        return result

    def limit_this_process(memory_bytes: int, seconds: float, file_bytes: int) -> None:
        """Nothing to do: the job object is already in force."""

else:
    import resource

    @contextmanager
    def confined(pid: int, memory_bytes: int) -> Iterator[None]:
        """Nothing to do: the worker limits itself before it opens the PDF."""
        yield

    def limit_this_process(memory_bytes: int, seconds: float, file_bytes: int) -> None:
        """Lower the hard limits. Raises OSError or ValueError if the system refuses."""
        # Counted from the current size, because an empty process on Apple silicon already
        # reserves several hundred GB of addresses that use no memory.
        _lower(resource.RLIMIT_AS, _address_space() + memory_bytes)
        # Backstop for the parent's timer. One second later the kernel kills without a signal
        # that could be ignored.
        _lower(resource.RLIMIT_CPU, math.ceil(seconds), extra=1)
        _lower(resource.RLIMIT_FSIZE, file_bytes)
        _lower(resource.RLIMIT_CORE, 0)  # a memory dump would contain document text
        _lower(resource.RLIMIT_NPROC, 0)  # no further processes; not enforced for root

    def _lower(kind: int, value: int, extra: int = 0) -> None:
        _, hard = resource.getrlimit(kind)
        allowed = [value + extra] + ([hard] if hard != resource.RLIM_INFINITY else [])
        resource.setrlimit(kind, (min(value, *allowed), min(allowed)))

    if sys.platform == "darwin":
        import ctypes

        _MACH_TASK_BASIC_INFO = 20

        class _TaskInfo(ctypes.Structure):
            _fields_ = (
                ("virtual_size", ctypes.c_uint64),
                ("resident_size", ctypes.c_uint64),
                ("resident_size_max", ctypes.c_uint64),
                ("user_time", ctypes.c_int32 * 2),
                ("system_time", ctypes.c_int32 * 2),
                ("policy", ctypes.c_int32),
                ("suspend_count", ctypes.c_int32),
            )

        def _address_space() -> int:
            system = ctypes.CDLL(None)
            system.mach_task_self.restype = ctypes.c_uint32
            system.task_info.argtypes = (
                ctypes.c_uint32,
                ctypes.c_uint32,
                ctypes.c_void_p,
                ctypes.c_void_p,
            )
            info = _TaskInfo()
            count = ctypes.c_uint32(ctypes.sizeof(info) // 4)
            status = system.task_info(
                system.mach_task_self(),
                _MACH_TASK_BASIC_INFO,
                ctypes.byref(info),
                ctypes.byref(count),
            )
            if status != 0:
                raise OSError("the memory size of the process is not available")
            return int(info.virtual_size)

    else:

        def _address_space() -> int:
            with open("/proc/self/statm", encoding="ascii") as handle:  # noqa: PTH123
                return int(handle.read().split()[0]) * resource.getpagesize()
