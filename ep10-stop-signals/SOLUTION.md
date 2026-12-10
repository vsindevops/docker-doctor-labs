# Lab 10 — Solution

Measured on Docker Desktop for Mac (Docker Desktop 4.100.0, Docker Engine 29.9.3, Compose 5.7.1, Apple Silicon).

In the terminal blocks below, `$` marks a command, `>` marks the second line of a command typed on two lines, and `⋮` marks output left out. Your times, process numbers and timestamps will be different.

## What the signals really mean

| You see | It really means |
|---|---|
| The stop takes the full wait | The app didn't act on Docker's polite `TERM`, so Docker sent `KILL` |
| `Exited (137)`, and `OOMKilled` is `false` | Killed by signal 9, `KILL` (128 + 9), and not for memory |
| `Exited (143)` | Ended by signal 15, `TERM` (128 + 15), the way a signal ends a program that has no handler for it: no cleanup |
| A stop in a fraction of a second, and `Exited (0)` | The app heard `TERM`, cleaned up, and ended by itself |

## The chart

| Try | PID 1 | The stop took | Exit code | Handover? |
|---|---|---|---|---|
| As it came | `sh /app/start.sh` | 3.1 s | 137 | no |
| After `exec` in `start.sh` | `python /app/app.py` | 3.1 s | 137 | no |
| After a `TERM` handler in `app.py` too | `python /app/app.py` | 0.1 s | 0 | yes |
| Bonus: `init: true`, with `exec`, without the handler | `/sbin/docker-init -- sh /app/start.sh` | 0.1 s | 143 | no |

## Start the shift, end the shift

On the laptop, Ctrl+C writes the handover:

```
$ python3 app/app.py
Night shift started. Checking the beds every 2 seconds.
Round 1: all beds checked
Round 2: all beds checked
^C
Handover: all beds fine after round 2. Shift over.
```

In Docker:

```
$ docker compose up -d
[+] up 2/2
 ✔ Network nightshift_default   Created                                                         0.0s
 ✔ Container nightshift-nurse-1 Started                                                         0.1s
$ time docker compose stop
[+] stop 1/1
 ✔ Container nightshift-nurse-1 Stopped                                                         3.1s
docker compose stop  0.05s user 0.03s system 2% cpu 3.181 total
```

3.1 seconds, by Compose's own timer. The logs:

```
$ docker compose logs
nurse-1  | Getting the ward ready...
nurse-1  | Night shift started. Checking the beds every 2 seconds.
nurse-1  | Round 1: all beds checked
nurse-1  | Round 2: all beds checked
nurse-1  | Round 3: all beds checked
nurse-1  | Round 4: all beds checked
```

Four rounds, and no handover.

```
$ docker compose ps -a --format "table {{.Name}}\t{{.Status}}"
NAME                 STATUS
nightshift-nurse-1   Exited (137) 6 seconds ago
$ docker inspect --format '{{.State.OOMKilled}}' nightshift-nurse-1
false
```

Exit code 137, but not out of memory. So who killed the nurse?

## Clue 1: two signals, 3 seconds apart

```
$ docker events --since 1m --until 0s --filter container=nightshift-nurse-1 \
>   --filter event=kill --format '{{.Time}} {{.Action}} {{.Actor.Attributes.signal}}'
1796920163 kill 15
1796920166 kill 9
$ kill -l 15 9
TERM
KILL
```

The first column is the time, in seconds. Docker sent `TERM` (15) first: a polite request to stop. 3 seconds later, it sent `KILL` (9), which can't be caught or ignored. And 128 + 9 = 137. That's how `docker stop` works. Docker's docs: "The main process inside the container will receive `SIGTERM`, and after a grace period, `SIGKILL`."

**3 seconds, or 10?** Docker's docs say the engine waits 10 seconds for Linux containers, and so does its code (`defaultStopTimeout = 10`, at `docker-v29.9.3`). The engine's `default-stop-timeout` setting changes it. Docker Desktop's engine on our Mac waited 3: a plain `docker stop` took 3.14 s too, and `docker compose stop -t 10` took 10.25 s. Measure yours with `time`.

## Clue 2: who is PID 1?

```
$ docker compose start
[+] start 1/1
 ✔ Container nightshift-nurse-1 Started                                                         0.1s
$ docker compose top
SERVICE  #   UID   PID   PPID  C   STIME  TTY  TIME      CMD
nurse    1   root  5760  5736  0   16:29  ?    00:00:00  sh /app/start.sh
nurse    1   root  5784  5760  0   16:29  ?    00:00:00  python /app/app.py
```

`docker compose top` numbers the processes as Docker's Linux machine sees them. Inside the container, the first one is PID 1: the shell running `start.sh`. Python is its child: its PPID is the shell's PID. Docker sent `TERM` to the shell. The shell didn't pass it on, and Python never heard it.

```
$ cat app/start.sh
#!/bin/sh
# Get the ward ready, then start the night shift.
echo "Getting the ward ready..."
python /app/app.py
```

## Fix 1: exec

Change the last line of `start.sh`:

```sh
#!/bin/sh
# Get the ward ready, then start the night shift.
echo "Getting the ward ready..."
exec python /app/app.py
```

`exec` runs Python in the shell's place: the same process, PID 1, now running Python. `app/` is shared into the container, so a restart runs the new script. (Compose leaves its last spinner frame on screen when the restart returns.)

```
$ docker compose restart
[+] restart 0/1
 ⠙ Container nightshift-nurse-1 Restarting                                                      3.1s
$ docker compose top
SERVICE  #   UID   PID   PPID  C   STIME  TTY  TIME      CMD
nurse    1   root  5866  5841  0   16:29  ?    00:00:00  python /app/app.py
```

One process: Python is PID 1 now. The restart took 3.1 s too: its stop half was killed, like every stop so far. Stop it:

```
$ time docker compose stop
[+] stop 1/1
 ✔ Container nightshift-nurse-1 Stopped                                                         3.1s
docker compose stop  0.05s user 0.03s system 2% cpu 3.174 total
$ docker compose logs --tail 2
nurse-1  | Round 3: all beds checked
nurse-1  | Round 4: all beds checked
$ docker compose ps -a --format "table {{.Name}}\t{{.Status}}"
NAME                 STATUS
nightshift-nurse-1   Exited (137) 6 seconds ago
```

Still 3.1 seconds, still 137, and still no handover. This time, the signal went straight to Python. So why didn't it stop?

## Clue 3: PID 1 is special

For a normal process, the default action for `TERM` is to end it. But PID 1 is protected. The Linux manual, kill(2): "The only signals that can be sent to process ID 1, the init process, are those for which init has explicitly installed signal handlers." `KILL` is the exception: it always gets through.

Python sets up a handler for `SIGINT`, the signal Ctrl+C sends. Python's docs: "SIGINT is translated into a KeyboardInterrupt exception if the parent process has not changed it." For `SIGTERM`, Python sets up nothing. So on the laptop, Ctrl+C worked. In the container, Python was PID 1 with no handler for `TERM`, and Linux dropped the signal.

## Fix 2: a TERM handler

Add two imports at the top of `app.py`, and a handler before the shift starts:

```python
⋮
import signal
import sys
import time
⋮
def end_shift(signum, frame):
    sys.exit(0)  # leave the loop the normal way, so the handover still runs


signal.signal(signal.SIGTERM, end_shift)
log("Night shift started. Checking the beds every 2 seconds.")
⋮
```

`sys.exit(0)` leaves the loop the normal way, so the `finally` block still writes the handover. Start it, then stop it:

```
$ docker compose start
[+] start 1/1
 ✔ Container nightshift-nurse-1 Started                                                         0.1s
$ time docker compose stop
[+] stop 1/1
 ✔ Container nightshift-nurse-1 Stopped                                                         0.1s
docker compose stop  0.05s user 0.03s system 42% cpu 0.174 total
$ docker compose logs --tail 2
nurse-1  | Round 2: all beds checked
nurse-1  | Handover: all beds fine after round 2. Shift over.
$ docker compose ps -a --format "table {{.Name}}\t{{.Status}}"
NAME                 STATUS
nightshift-nurse-1   Exited (0) 6 seconds ago
```

A tenth of a second, the handover, and exit code 0.

## Bonus: init: true

Take the handler out of `app.py` again (keep `exec` in `start.sh`), and add `init: true` to the service:

```yaml
name: nightshift

services:
  nurse:
    image: python:3.12-slim
    command: sh /app/start.sh
    volumes:
      - ./app:/app:ro
    init: true
```

Then start it again. (This part was captured from a clean start, so Compose created the network too. If you go straight on from the fix above, it prints only `[+] up 1/1` and the container's line.)

```
$ docker compose up -d
[+] up 2/2
 ✔ Network nightshift_default   Created                                                         0.0s
 ✔ Container nightshift-nurse-1 Started                                                         0.1s
$ docker compose top
SERVICE  #   UID   PID   PPID  C   STIME  TTY  TIME      CMD
nurse    1   root  6119  6096  0   16:30  ?    00:00:00  /sbin/docker-init -- sh /app/start.sh
nurse    1   root  6143  6119  0   16:30  ?    00:00:00  python /app/app.py
```

PID 1 is now Docker's tiny init, `docker-init`. It passes signals on to its child: Python, which is no longer PID 1.

```
$ time docker compose stop
[+] stop 1/1
 ✔ Container nightshift-nurse-1 Stopped                                                         0.1s
docker compose stop  0.06s user 0.03s system 50% cpu 0.182 total
$ docker compose logs --tail 2
nurse-1  | Round 1: all beds checked
nurse-1  | Round 2: all beds checked
```

A tenth of a second! But:

```
$ docker compose ps -a --format "table {{.Name}}\t{{.Status}}"
NAME                 STATUS
nightshift-nurse-1   Exited (143) 6 seconds ago
$ kill -l 143
TERM
```

143 = 128 + 15. `TERM` ended Python at once, the way a signal ends a program with no handler for it. No `finally`, no handover. Fast is not the same as clean. Put the handler back in `app.py`, and the stop is clean again, init and all:

```
$ docker compose start
[+] start 1/1
 ✔ Container nightshift-nurse-1 Started                                                         0.1s
$ time docker compose stop
[+] stop 1/1
 ✔ Container nightshift-nurse-1 Stopped                                                         0.1s
docker compose stop  0.05s user 0.03s system 45% cpu 0.170 total
$ docker compose logs --tail 2
nurse-1  | Round 2: all beds checked
nurse-1  | Handover: all beds fine after round 2. Shift over.
$ docker compose ps -a --format "table {{.Name}}\t{{.Status}}"
NAME                 STATUS
nightshift-nurse-1   Exited (0) 6 seconds ago
```

All eight ways, measured on this lab's own files:

| PID 1 | `start.sh` | `app.py` | The stop took | Exit code | Handover? |
|---|---|---|---|---|---|
| `sh` | no `exec` | no handler | 3.19 s | 137 | no |
| `docker-init` | no `exec` | no handler | 0.15 s | 143 | no |
| `sh` | no `exec` | handler | 3.16 s | 137 | no |
| `docker-init` | no `exec` | handler | 0.16 s | 143 | no |
| `python` | `exec` | no handler | 3.17 s | 137 | no |
| `docker-init` | `exec` | no handler | 0.13 s | 143 | no |
| `python` | `exec` | handler | 0.16 s | 0 | yes |
| `docker-init` | `exec` | handler | 0.17 s | 0 | yes |

Only `exec` plus a handler stops cleanly. `init: true` doesn't rescue a start script without `exec`, even with the handler: the init passes `TERM` to the shell, the shell ends, and when PID 1 ends, Linux ends everything left in the container. The Linux manual, pid_namespaces(7): "the kernel terminates all of the processes in the namespace via a SIGKILL signal."

Clean up:

```
$ docker compose down
[+] down 2/2
 ✔ Container nightshift-nurse-1 Removed                                                         0.0s
 ✔ Network nightshift_default   Removed                                                         0.1s
```

## Another fix, when you can't change the code

Python already handles `SIGINT`. So keep `exec` in `start.sh`, keep the lab's original `app.py`, and ask Docker to send `SIGINT` instead of `TERM`. In `compose.yaml`, under the `nurse` service:

```yaml
    stop_signal: SIGINT
```

Measured: the stop took 0.27 s, the exit code was 0, and the handover was written. (Ctrl+C's `print()` adds one empty line to the logs just before it.) In a Dockerfile, the same setting is `STOPSIGNAL SIGINT`. Some images already set their own: `nginx` stops with `SIGQUIT`.

## Where you'll meet it at work

1. **Releases.** Replacing a container starts with a stop. An app that ignores `TERM` is killed at the end of the grace period, in the middle of whatever it was doing: a request half answered, a job half done. And every release waits the full grace period for it.
2. **CI.** `docker compose down` waits the full grace period for every container that ignores `TERM`.
3. **Dockerfiles.** `CMD python app.py`, without square brackets, is the shell form: Docker runs it as `/bin/sh -c python app.py`. In `python:3.12-slim`, that shell stays as PID 1 (measured: Python ran as PID 7). Use the exec form, `CMD ["python", "app.py"]`, or `exec` in your start script.
4. **Kubernetes.** The kubelet sends `TERM`, waits the Pod's grace period (30 seconds by default), then sends `KILL`. The same fix works there.
5. **When cleanup needs more time.** Give it more: `stop_grace_period` in Compose, or `--stop-timeout` on `docker run`.

## Next episode

Episode 11: `No space left on device`. Docker is eating your disk. We find out where the space went, and clean up safely.

## The interview answer

> "Why does my container take so long to stop, and exit with 137?"

`docker stop` sends `TERM` to PID 1, waits (10 seconds by default on Linux), then sends `KILL`: 128 + 9 = 137. If the stop always takes the full wait, the app never handled `TERM`. Either a shell is PID 1 and doesn't pass it on, or the app is PID 1 with no handler, and Linux drops the signal. So I use `exec` (or the exec form of `CMD`), handle `TERM` in the app, and prove it: the stop takes a fraction of a second, and the exit code is 0.
