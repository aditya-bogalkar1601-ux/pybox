import argparse
import os
import signal
import time
from pybox import container, state

def main():
    parser = argparse.ArgumentParser(prog="pybox", description="A tiny container runtime")
    sub = parser.add_subparsers(dest="command", required=True)

    run = sub.add_parser("run", help="run a command in a container")
    run.add_argument("--memory", default="256m", help="memory limit, e.g. 100m")
    run.add_argument("--cpus", type=float, default=1.0, help="CPU limit, e.g. 0.5")
    run.add_argument("--hostname", default="pybox", help="hostname inside container")
    run.add_argument("image", help="image name, e.g. alpine")
    run.add_argument("cmd", nargs=argparse.REMAINDER, help="command to run")

    sub.add_parser("ps", help="list running containers")

    stop = sub.add_parser("stop", help="stop a running container")
    pull = sub.add_parser("pull", help="download an image from Docker Hub")
    pull.add_argument("image", help="e.g. alpine, python:alpine, ubuntu:24.04")
    stop.add_argument("id", help="container id (from pybox ps)")

    args = parser.parse_args()

    if args.command == "run":
        container.run(args.cmd, hostname=args.hostname, image=args.image,
                      memory=args.memory, cpus=args.cpus)

    elif args.command == "ps":
        print(f"{'ID':<12}{'PID':<8}{'IMAGE':<10}{'STARTED':<12}COMMAND")
        for r in state.list_all():
            if state.is_alive(r["pid"]):
                started = time.strftime("%H:%M:%S", time.localtime(r["started"]))
                print(f"{r['id']:<12}{r['pid']:<8}{r['image']:<10}{started:<12}{r['cmd']}")

    elif args.command == "stop":
        for r in state.list_all():
            if r["id"].startswith(args.id):
                os.kill(r["pid"], signal.SIGTERM)
                print(f"stopped {r['id']}")
                return
        print(f"no container matching '{args.id}'")
    elif args.command == "pull":
        from pybox.image import pull as pull_image
        from pybox.container import images_dir
        safe = args.image.replace(":", "_").replace("/", "_")
        pull_image(args.image, os.path.join(images_dir(), safe))

if __name__ == "__main__":
    main()