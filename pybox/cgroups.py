from pathlib import Path

CGROUP_ROOT = Path("/sys/fs/cgroup")

def parse_size(s):
    """'50m' -> 52428800 bytes"""
    s = s.strip().lower()
    units = {"k": 1024, "m": 1024**2, "g": 1024**3}
    if s and s[-1] in units:
        return int(float(s[:-1]) * units[s[-1]])
    return int(s)

class Cgroup:
    """A kernel-enforced resource box."""

    def __init__(self, name, memory="256m", cpus=1.0):
        self.path = CGROUP_ROOT / f"pybox-{name}"
        self.path.mkdir(exist_ok=True)
        (self.path / "memory.max").write_text(str(parse_size(memory)))
        try:
            (self.path / "memory.swap.max").write_text("0")
        except OSError:
            pass
        (self.path / "cpu.max").write_text(f"{int(cpus * 100000)} 100000")

    def add(self, pid):
        (self.path / "cgroup.procs").write_text(str(pid))

    def cleanup(self):
        try:
            self.path.rmdir()
        except OSError:
            pass