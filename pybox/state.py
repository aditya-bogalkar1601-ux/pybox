import json
import os
import random
import shutil

STATE_DIR = "/run/pybox"

def new_id():
    return "".join(random.choices("0123456789abcdef", k=8))

def save(cid, info):
    path = os.path.join(STATE_DIR, cid)
    os.makedirs(path, exist_ok=True)
    with open(os.path.join(path, "state.json"), "w") as f:
        json.dump(info, f)

def remove(cid):
    shutil.rmtree(os.path.join(STATE_DIR, cid), ignore_errors=True)

def list_all():
    result = []
    if not os.path.isdir(STATE_DIR):
        return result
    for cid in sorted(os.listdir(STATE_DIR)):
        try:
            with open(os.path.join(STATE_DIR, cid, "state.json")) as f:
                result.append(json.load(f))
        except OSError:
            pass
    return result

def is_alive(pid):
    try:
        os.kill(pid, 0)   # signal 0 = existence check
        return True
    except ProcessLookupError:
        return False      # really dead
    except PermissionError:
        return True       # alive, just owned by root