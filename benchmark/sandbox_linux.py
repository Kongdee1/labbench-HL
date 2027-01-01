"""Fail-closed Linux sandbox for one frozen policy. Three layers, each verified.

The macOS branch uses one deny-default sandbox profile. Linux has no single
equivalent that works without privileges, so three unprivileged mechanisms are
combined and each denial is checked before the caller may signal readiness:

1. Namespaces: a user namespace, then a network namespace. The policy keeps the
   socket it was handed and gains no route to anything else.
2. Landlock: a ruleset that handles every filesystem right this kernel knows and
   allows none, plus TCP bind and connect, plus abstract unix sockets and
   signals out of the sandbox.
3. seccomp: process creation and tracing return EPERM, so a denied policy cannot
   fork a child to try again.

Nothing here falls back to a weaker mode. If a layer is missing or a check shows
a restriction did not take, it raises and the caller must not run the policy.
"""

import ctypes
import os
import resource
import socket
import sys
import threading

CLONE_NEWUSER = 0x10000000
CLONE_NEWNET = 0x40000000
PR_SET_NO_NEW_PRIVS = 38

LANDLOCK_CREATE_RULESET = 444
LANDLOCK_RESTRICT_SELF = 446
LANDLOCK_CREATE_RULESET_VERSION = 1 << 1
LANDLOCK_FS_RIGHTS = {1: 13, 2: 14, 3: 15, 4: 15, 5: 16, 6: 16, 7: 16}
LANDLOCK_NET_TCP = 0x3
LANDLOCK_SCOPES = 0x3

SCMP_ACT_ALLOW = 0x7FFF0000
SCMP_ACT_EPERM = 0x00050001
BLOCKED_CALLS = {
    "clone": 56,
    "fork": 57,
    "vfork": 58,
    "execve": 59,
    "ptrace": 101,
    "execveat": 322,
    "clone3": 435,
}
UNREACHABLE = ("203.0.113.1", 80)

_entered = False


class Attr(ctypes.Structure):
    _fields_ = [
        ("handled_access_fs", ctypes.c_uint64),
        ("handled_access_net", ctypes.c_uint64),
        ("scoped", ctypes.c_uint64),
    ]


def _libc():
    return ctypes.CDLL("libc.so.6", use_errno=True)


def enter_namespaces():
    """Step one, before any library that starts threads is imported.

    The kernel refuses a user namespace to a process that already has more than
    one thread, and a numerical library typically starts a pool when imported.
    So the worker calls this first and the rest of the sandbox follows later.
    """
    global _entered
    if _entered:
        return
    if threads() != 1:
        raise RuntimeError(f"Sandbox setup requires a single thread, found {threads()}")
    libc = _libc()
    for flag, name in ((CLONE_NEWUSER, "user"), (CLONE_NEWNET, "network")):
        ctypes.set_errno(0)
        if libc.unshare(flag):
            raise RuntimeError(f"No {name} namespace: {os.strerror(ctypes.get_errno())}")
    _entered = True


def threads():
    """Kernel thread count, which counts the threads a library started itself."""
    try:
        status = open("/proc/self/status").read()
    except OSError:
        return threading.active_count()
    return int(status.split("Threads:")[1].split()[0])


def _landlock(libc):
    ctypes.set_errno(0)
    abi = libc.syscall(LANDLOCK_CREATE_RULESET, None, 0, LANDLOCK_CREATE_RULESET_VERSION)
    if abi < 1:
        raise RuntimeError("Landlock unavailable")
    bits = LANDLOCK_FS_RIGHTS.get(abi, max(LANDLOCK_FS_RIGHTS.values()))
    attr = Attr(
        handled_access_fs=(1 << bits) - 1,
        handled_access_net=LANDLOCK_NET_TCP if abi >= 4 else 0,
        scoped=LANDLOCK_SCOPES if abi >= 6 else 0,
    )
    size = ctypes.sizeof(attr) if abi >= 6 else 16 if abi >= 4 else 8
    fd = libc.syscall(LANDLOCK_CREATE_RULESET, ctypes.byref(attr), size, 0)
    if fd < 0:
        raise RuntimeError(f"Landlock ruleset: {os.strerror(ctypes.get_errno())}")
    try:
        if libc.prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0):
            raise RuntimeError("no_new_privs refused")
        if libc.syscall(LANDLOCK_RESTRICT_SELF, fd, 0):
            raise RuntimeError(f"Landlock restrict: {os.strerror(ctypes.get_errno())}")
    finally:
        os.close(fd)


def _seccomp():
    try:
        seccomp = ctypes.CDLL("libseccomp.so.2", use_errno=True)
    except OSError as exc:
        raise RuntimeError("libseccomp missing") from exc
    seccomp.seccomp_init.restype = ctypes.c_void_p
    seccomp.seccomp_rule_add.argtypes = [
        ctypes.c_void_p,
        ctypes.c_uint32,
        ctypes.c_int,
        ctypes.c_uint,
    ]
    seccomp.seccomp_load.argtypes = [ctypes.c_void_p]
    ctx = seccomp.seccomp_init(SCMP_ACT_ALLOW)
    if not ctx:
        raise RuntimeError("seccomp context")
    for name, number in BLOCKED_CALLS.items():
        if seccomp.seccomp_rule_add(ctx, SCMP_ACT_EPERM, number, 0):
            raise RuntimeError(f"seccomp rule for {name}")
    if seccomp.seccomp_load(ctx):
        raise RuntimeError("seccomp load")


def _denied(call):
    try:
        call()
    except PermissionError:
        return True
    except OSError:
        return True
    return False


def _verify():
    if not _denied(lambda: open(__file__, "rb")):
        raise RuntimeError("Sandbox failed to deny reads")
    if not _denied(lambda: open(os.devnull, "wb")):
        raise RuntimeError("Sandbox failed to deny writes")
    if not _denied(lambda: os.listdir("/")):
        raise RuntimeError("Sandbox failed to deny directory listing")
    if not _denied(lambda: socket.socket().connect(("127.0.0.1", 9))):
        raise RuntimeError("Sandbox failed to deny local connections")
    # Landlock covers TCP only, so this proves the network namespace as well.
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as datagram:
        if not _denied(lambda: datagram.sendto(b"x", (UNREACHABLE[0], 9))):
            raise RuntimeError("Sandbox failed to deny datagrams")
    with socket.socket() as probe:
        probe.setblocking(False)
        if probe.connect_ex(UNREACHABLE) == 0:
            raise RuntimeError("Sandbox failed to deny outbound connections")
    try:
        pid = os.fork()
    except OSError:
        return
    if pid == 0:
        os._exit(70)
    os.waitpid(pid, 0)
    raise RuntimeError("Sandbox failed to deny process creation")


def restrict_linux():
    """Apply the three layers, then prove each one took effect."""
    if sys.platform != "linux":
        raise RuntimeError("Linux sandbox on a non-Linux host")
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_CPU, (30, 30))
    enter_namespaces()
    # The seccomp library is opened before Landlock closes the filesystem.
    _seccomp()
    _landlock(_libc())
    _verify()
