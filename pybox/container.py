import ctypes
import os
import sys

libc = ctypes.CDLL("libc.so.6", use_errno=True)

# namespace flags (from /usr/include/linux/sched.h)
CLONE_NEWUTS = 0x04000000   # hostname
CLONE_NEWPID = 0x20000000   # process IDs
CLONE_NEWNS  = 0x00020000   # mounts

def _check(result, what):
    """Raise a readable error if a libc call failed."""
    if result != 0:
        e = ctypes.get_errno()
        raise OSError(e, f"{what} failed: {os.strerror(e)}")

def run(cmd, hostname="pybox"):
    if not cmd:
        print("error: no command given", file=sys.stderr)
        sys.exit(1)

    if os.geteuid() != 0:
        print("error: pybox needs root. Run with: sudo python3 -m pybox.cli ...",
              file=sys.stderr)
        sys.exit(1)

    # step into new namespaces (affects children we create after this)
    _check(libc.unshare(CLONE_NEWUTS | CLONE_NEWPID | CLONE_NEWNS), "unshare")

    pid = os.fork()

    if pid == 0:
        # --- child: inside the new namespaces ---
        _check(libc.sethostname(hostname.encode(), len(hostname)), "sethostname")
        try:
            os.execvp(cmd[0], cmd)
        except FileNotFoundError:
            print(f"error: command not found: {cmd[0]}", file=sys.stderr)
            os._exit(127)
    else:
        _, status = os.waitpid(pid, 0)
        sys.exit(os.waitstatus_to_exitcode(status))