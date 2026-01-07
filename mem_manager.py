import os, json, time
import psutil
from phase2.sched.agent import read_gpu

POLL_S = 1.0

# Pressure thresholds for 6GB GPU (MiB)
# Tune if needed, but these are good defaults for RTX 3060 6GB laptop.
YELLOW_USED = 4600   # ~75%
RED_USED    = 5400   # ~88%

# Hysteresis so we don't thrash suspend/resume
RESUME_BELOW = 4300  # resume train only when mem drops below this

LOG_PATH = "phase3/logs/mem_manager.jsonl"
PID_MAP_PATH = "phase2/logs/pid_map.jsonl"

def _ensure_dirs():
    os.makedirs("phase3/logs", exist_ok=True)

def load_pid_map():
    """
    Reads pid_map.jsonl and returns the latest known type for each pid.
    Format lines: {"ts":..., "job":"train1", "type":"train", "pid":1234}
    """
    m = {}
    if not os.path.exists(PID_MAP_PATH):
        return m
    with open(PID_MAP_PATH, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                o = json.loads(line)
                pid = int(o.get("pid"))
                m[pid] = {"job": o.get("job"), "type": o.get("type")}
            except Exception:
                pass
    return m

def log(obj):
    _ensure_dirs()
    with open(LOG_PATH, "a", encoding="utf-8") as f:
        f.write(json.dumps(obj) + "\n")

def proc_exists(pid: int) -> bool:
    return psutil.pid_exists(pid)

def suspend(pid: int):
    p = psutil.Process(pid)
    p.suspend()

def resume(pid: int):
    p = psutil.Process(pid)
    p.resume()

def classify(mem_used_mib: int):
    if mem_used_mib >= RED_USED:
        return "RED"
    if mem_used_mib >= YELLOW_USED:
        return "YELLOW"
    return "GREEN"

def main():
    _ensure_dirs()
    log({"ts": time.time(), "event": "boot", "yellow": YELLOW_USED, "red": RED_USED, "resume_below": RESUME_BELOW})

    suspended_train_pids = set()
    last_state = None
    last_log_ts = 0


    while True:
        st = read_gpu(0)
        if not st:
            log({"ts": time.time(), "event": "no_gpu_stats"})
            time.sleep(POLL_S)
            continue

        mem_used = int(st["mem_used_mib"])
        state = classify(mem_used)

        pid_map = load_pid_map()
        train_pids = [pid for pid, meta in pid_map.items() if meta.get("type") == "train" and proc_exists(pid)]
        infer_pids = [pid for pid, meta in pid_map.items() if meta.get("type") == "infer" and proc_exists(pid)]

        # Remove dead pids from suspended set
        suspended_train_pids = {pid for pid in suspended_train_pids if proc_exists(pid)}

        # Log state transitions OR heartbeat every 2s
        now = time.time()
        if state != last_state or (now - last_log_ts) > 2.0:
            log({
                "ts": now, "event": "state",
                "state": state, "mem_used_mib": mem_used,
                "util_gpu": int(st.get("util_gpu", -1)),
                "train_pids": train_pids, "infer_pids": infer_pids,
                "suspended_train_pids": sorted(list(suspended_train_pids))
            })
            last_state = state
            last_log_ts = now

        # Policy:
        # - If RED and there is training running: suspend training (keep inference running)
        # - Resume training only when memory drops below RESUME_BELOW
        if state == "RED":
            for pid in train_pids:
                if pid not in suspended_train_pids:
                    try:
                        suspend(pid)
                        suspended_train_pids.add(pid)
                        log({"ts": time.time(), "event": "suspend", "pid": pid, "reason": "RED_mem",
                             "mem_used_mib": mem_used})
                    except Exception as e:
                        log({"ts": time.time(), "event": "suspend_fail", "pid": pid, "err": str(e)})
        else:
            # resume rule with hysteresis
            if mem_used <= RESUME_BELOW and suspended_train_pids:
                for pid in sorted(list(suspended_train_pids)):
                    try:
                        resume(pid)
                        log({"ts": time.time(), "event": "resume", "pid": pid, "reason": "mem_below_resume",
                             "mem_used_mib": mem_used})
                    except Exception as e:
                        log({"ts": time.time(), "event": "resume_fail", "pid": pid, "err": str(e)})
                suspended_train_pids.clear()

        time.sleep(POLL_S)

if __name__ == "__main__":
    main()