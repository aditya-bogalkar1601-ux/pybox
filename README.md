# pybox — a container runtime from scratch in Python

A minimal Docker-like container runtime built in pure Python (zero
dependencies), implementing Linux namespaces, cgroups v2, and
pivot_root through raw syscalls via ctypes.

## What it does

    # download an image straight from Docker Hub (no Docker installed)
    python3 -m pybox.cli pull python:alpine

    # run it isolated, with kernel-enforced resource limits
    sudo python3 -m pybox.cli run --memory 50m --cpus 0.5 python:alpine python3

    # manage running containers
    python3 -m pybox.cli ps
    sudo python3 -m pybox.cli stop <id>

Inside the container: its own filesystem (host disk unreachable), its
own PID space (the process believes it is PID 1), its own hostname,
and CPU/memory limits enforced by the kernel — exceed the memory cap
and the OOM killer terminates the process.

## How it works

    parent: create cgroup (memory.max / cpu.max) → unshare(PID ns) → fork
    child:  unshare(UTS + mount ns) → sethostname → pivot_root into image
            → mount /proc → mknod /dev/{null,zero,...} → execvp(command)
    parent: add child to cgroup → write state file → waitpid → cleanup

Images are pulled with the Docker Registry HTTP API v2: anonymous
token → manifest (with multi-arch index resolution) → layer blobs,
extracted in order to build the root filesystem.

## Bugs I fought (the fun part)

- **Empty /dev**: `head -c 100m /dev/zero` failed inside the container —
  image tarballs ship an empty /dev; the runtime must mknod device nodes.
- **Mount namespace leak**: unsharing the mount ns before fork() put the
  *parent* in the container's namespace too, so state files were written
  inside the image's filesystem. Fix: child unshares its own mount ns.
- **Vanishing stdlib**: os.execvp lazily imports `warnings` for PATH
  lookup — which fails after pivot_root because Python's stdlib is on the
  now-unreachable host disk. Fix: pre-import before swapping roots.

## Requirements

Linux with cgroups v2 (tested on Ubuntu under WSL2, kernel 6.6),
Python 3.10+, root for `run`/`stop`.

## Limitations / next steps

No network namespace yet (containers share the host network), no
overlayfs (containers write into the image folder), no `exec` into a
running container. All three are planned.