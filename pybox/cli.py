import argparse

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

    args = parser.parse_args()

    if args.command == "run":
        print(f"would run {args.cmd} in image '{args.image}' "
              f"(memory={args.memory}, cpus={args.cpus}, hostname={args.hostname})")
    elif args.command == "ps":
        print("no containers yet")

if __name__ == "__main__":
    main()