import os
import sys

def run(cmd):
    """Run cmd as a child process, wait for it, exit with its code."""
    if not cmd:
        print("error: no command given", file=sys.stderr)
        sys.exit(1)

    pid = os.fork()          # duplicate this process into parent + child

    if pid == 0:
        # --- child: all container setup will happen here later ---
        try:
            os.execvp(cmd[0], cmd)   # replace child with the target program
        except FileNotFoundError:
            print(f"error: command not found: {cmd[0]}", file=sys.stderr)
            os._exit(127)
    else:
        # --- parent: wait for the child to finish ---
        _, status = os.waitpid(pid, 0)
        sys.exit(os.waitstatus_to_exitcode(status))