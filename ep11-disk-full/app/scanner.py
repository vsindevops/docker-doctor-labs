"""The X-ray room's scanner: it saves a scan every half second, and keeps only the last 10."""
import os
import signal
import sys
import time

SCANS = "/scans"
KEEP = 10                                # older scans are deleted
LOG_FILE = os.environ.get("LOG_FILE")    # set in compose.yaml


def end_shift(signum, frame):
    sys.exit(0)                          # stop at once when Docker asks (Episode 10)


signal.signal(signal.SIGTERM, end_shift)
log_file = open(LOG_FILE, "a") if LOG_FILE else None


def log(line, debug=""):
    print(line, flush=True)              # the short line: docker compose logs
    if log_file:                         # the long line, for debugging: the log file
        try:
            log_file.write(f"{time.strftime('%H:%M:%S')} {line} {debug}\n")
            log_file.flush()
        except OSError:
            pass


n = 0
while True:
    n += 1
    path = f"{SCANS}/scan-{n:04}.raw"
    scan = os.urandom(100_000)           # one scan: 100 KB
    try:
        with open(path, "wb") as f:
            f.write(scan)
    except OSError as e:
        if os.path.exists(path):
            os.remove(path)
        log(f"Scan {n} NOT saved: {e}")
        time.sleep(1)
        continue
    old = f"{SCANS}/scan-{n - KEEP:04}.raw"
    if os.path.exists(old):
        os.remove(old)
    log(f"Scan {n} saved.", debug="data=" + scan.hex())
    time.sleep(0.5)
