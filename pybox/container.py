import ctypes
import os
import stat
import sys
import time
import warnings

from pybox.cgroups import Cgroup
from pybox import state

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
    user = os.environ.get("SUDO_USER")
    home = f"/home/{user}" if user else os.path.expanduser("~")
    return os.path.join(home, "pybox-images")

def setup_rootfs(image):
    """Swap what this process sees as '/' to the image folder."""
    new_root = os.path.join(images_dir(), image.replace(":", "_").replace("/", "_"))
    if not os.path.isdir(new_root):
        print(f"error: image '{image}' not found at {new_root}", file=sys.stderr)
        os._exit(1)

    _check(libc.mount(b"none", b"/", None, MS_REC | MS_PRIVATE, None), "mount private")
    _check(libc.mount(new_root.encode(), new_root.encode(), None,
                      MS_BIND | MS_REC, None), "bind mount")
    old = os.path.join(new_root, "old_root")
    os.makedirs(old, exist_ok=True)
    _check(libc.syscall(SYS_PIVOT_ROOT, new_root.encode(), old.encode()), "pivot_root")
    os.chdir("/")
    os.makedirs("/proc", exist_ok=True)
    _check(libc.mount(b"proc", b"/proc", b"proc", 0, None), "mount proc")
    os.makedirs("/dev", exist_ok=True)
    _check(libc.mount(b"tmpfs", b"/dev", b"tmpfs", 0, None), "mount dev")
    devices = {"null": (1, 3), "zero": (1, 5), "random": (1, 8),
               "urandom": (1, 9), "tty": (5, 0)}
    for name, (major, minor) in devices.items():
        os.mknod(f"/dev/{name}", 0o666 | stat.S_IFCHR, os.makedev(major, minor))
    _check(libc.umount2(b"/old_root", MNT_DETACH), "umount old root")
    os.rmdir("/old_root")

def run(cmd, hostname="pybox", image="host", memory="256m", cpus=1.0):
    if not cmd:
        print("error: no command given", file=sys.stderr)
        sys.exit(1)
    if os.geteuid() != 0:
        print("error: pybox needs root. Run with sudo.", file=sys.stderr)
        sys.exit(1)

    cid = state.new_id()
    cg = Cgroup(name=cid, memory=memory, cpus=cpus)

    _check(libc.unshare(CLONE_NEWPID), "unshare pid")

    pid = os.fork()
    if pid == 0:
        # --- child ---
        _check(libc.unshare(CLONE_NEWUTS | CLONE_NEWNS), "unshare uts/ns")
        _check(libc.sethostname(hostname.encode(), len(hostname)), "sethostname")
        if image != "host":
            setup_rootfs(image)
            os.environ["PATH"] = "/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"
        try:
            os.execvp(cmd[0], cmd)
        except FileNotFoundError:
            print(f"error: command not found: {cmd[0]}", file=sys.stderr)
            os._exit(127)
    else:
        # --- parent ---
        cg.add(pid)
        state.save(cid, {"id": cid, "pid": pid, "image": image,
                         "cmd": " ".join(cmd), "started": time.time()})
        _, status = os.waitpid(pid, 0)
        state.remove(cid)
        cg.cleanup()
        sys.exit(os.waitstatus_to_exitcode(status)) 