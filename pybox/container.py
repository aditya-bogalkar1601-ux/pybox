import ctypes
import os
import sys

libc = ctypes.CDLL("libc.so.6", use_errno=True)

# namespace flags
CLONE_NEWUTS = 0x04000000
CLONE_NEWPID = 0x20000000
CLONE_NEWNS  = 0x00020000

# mount flags
MS_REC     = 0x4000
MS_PRIVATE = 0x40000
MS_BIND    = 0x1000
MNT_DETACH = 2
SYS_PIVOT_ROOT = 155   # syscall number on x86_64

def _check(result, what):
    if result != 0:
        e = ctypes.get_errno()
        raise OSError(e, f"{what} failed: {os.strerror(e)}")

def images_dir():
    # find images even when running under sudo
    user = os.environ.get("SUDO_USER")
    home = f"/home/{user}" if user else os.path.expanduser("~")
    return os.path.join(home, "pybox-images")

def setup_rootfs(image):
    """Swap what this process sees as '/' to the image folder."""
    new_root = os.path.join(images_dir(), image)
    if not os.path.isdir(new_root):
        print(f"error: image '{image}' not found at {new_root}", file=sys.stderr)
        os._exit(1)

    # 1. keep our mount changes private to this container
    _check(libc.mount(b"none", b"/", None, MS_REC | MS_PRIVATE, None), "mount private")
    # 2. pivot_root needs new_root to be a mount point: bind it onto itself
    _check(libc.mount(new_root.encode(), new_root.encode(), None,
                      MS_BIND | MS_REC, None), "bind mount")
    # 3. swap roots: new_root becomes '/', old '/' parks at /old_root
    old = os.path.join(new_root, "old_root")
    os.makedirs(old, exist_ok=True)
    _check(libc.syscall(SYS_PIVOT_ROOT, new_root.encode(), old.encode()), "pivot_root")
    os.chdir("/")
    # 4. mount /proc so `ps` shows only container processes
    os.makedirs("/proc", exist_ok=True)
    _check(libc.mount(b"proc", b"/proc", b"proc", 0, None), "mount proc")
    # 5. throw away the door back to the host disk
    _check(libc.umount2(b"/old_root", MNT_DETACH), "umount old root")
    os.rmdir("/old_root")

def run(cmd, hostname="pybox", image="host"):
    if not cmd:
        print("error: no command given", file=sys.stderr)
        sys.exit(1)
    if os.geteuid() != 0:
        print("error: pybox needs root. Run with sudo.", file=sys.stderr)
        sys.exit(1)

    _check(libc.unshare(CLONE_NEWUTS | CLONE_NEWPID | CLONE_NEWNS), "unshare")

    pid = os.fork()
    if pid == 0:
        # --- child ---
        _check(libc.sethostname(hostname.encode(), len(hostname)), "sethostname")
        if image != "host":
            setup_rootfs(image)
        try:
            os.execvp(cmd[0], cmd)
        except FileNotFoundError:
            print(f"error: command not found: {cmd[0]}", file=sys.stderr)
            os._exit(127)
    else:
        _, status = os.waitpid(pid, 0)
        sys.exit(os.waitstatus_to_exitcode(status))