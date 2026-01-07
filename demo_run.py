import subprocess, sys, time, os

def main():
    os.makedirs("phase3/logs", exist_ok=True)

    # Start memory manager
    mm_out = open("phase3/logs/mm.stdout.txt", "w", encoding="utf-8")
    mm_err = open("phase3/logs/mm.stderr.txt", "w", encoding="utf-8")
    mm = subprocess.Popen([sys.executable, "-m", "phase3.mem_manager"], stdout=mm_out, stderr=mm_err)

    # Start scheduler (will exit once jobs finish)
    sch_out = open("phase3/logs/sched.stdout.txt", "w", encoding="utf-8")
    sch_err = open("phase3/logs/sched.stderr.txt", "w", encoding="utf-8")
    sch = subprocess.Popen([sys.executable, "-m", "phase2.sched.scheduler"], stdout=sch_out, stderr=sch_err)

    code = sch.wait()

    # Let manager run a tiny bit longer to log final state
    time.sleep(3)

    # Stop memory manager
    mm.terminate()
    try:
        mm.wait(timeout=5)
    except Exception:
        mm.kill()

    mm_out.close(); mm_err.close()
    sch_out.close(); sch_err.close()

    print("scheduler exit:", code)
    print("logs in phase3/logs and phase2/logs")

if __name__ == "__main__":
    main()
