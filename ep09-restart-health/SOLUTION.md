# Lab 09 — Solution

Measured on Docker Desktop for Mac (Docker Engine 29.9.3, Compose 5.7.1, Apple Silicon).

In the terminal blocks below, `$` marks a command, and `⋮` marks output left out. A restart loop runs on the clock, so your times and counts will be a little different. After a failed command, Docker Desktop also prints a hint about its AI assistant, Gordon: it's left out here.

## What the signals really mean

| You see | It really means |
|---|---|
| `Restarting (1)` | The container keeps exiting, here with exit code 1, and its restart policy keeps starting it again |
| `(unhealthy)` | Its health check keeps failing. Docker writes that down, and does nothing about it: no restart |
| `Healthy` from `up --wait`, for a service with **no** health check | Only "it was running when Compose looked" |

## The chart

| Patient | What Compose says | The truth | The clue | The cause | The fix |
|---|---|---|---|---|---|
| `api` | `Healthy` | It dies at once, again and again | `Restarting (1)`; the same last words in every life, `api: config error: PORT is not set`; Compose's warning, `The "API_PORT" variable is not set` | No `.env` file (`.gitignore` keeps it out of git), so `PORT` is empty | `cp .env.example .env` |
| `web` | `unhealthy` | It answers every request | The health log: `/bin/sh: 1: curl: not found`, then `Connection refused` | The check uses `curl`, which the image doesn't have, and port 8080, which only exists outside the container | A check with Python, on port 8000 |

## Start it the way CI does

```
$ docker compose up -d --wait
WARN[0000] The "API_PORT" variable is not set. Defaulting to a blank string.
[+] up 2/3
 ✔ Network vitals_default Created                                                               0.0s
 ⠦ Container vitals-web-1 Waiting                                                              15.7s
 ✔ Container vitals-api-1 Healthy                                                               0.7s
container vitals-web-1 is unhealthy
```

Compose's docs: "With `--wait`, the command exits once the services are running or healthy, and leaves them running." The command failed, and both services are still running, so look at them:

```
$ docker compose ps --format "table {{.Name}}\t{{.Status}}"
WARN[0000] The "API_PORT" variable is not set. Defaulting to a blank string.
NAME           STATUS
vitals-api-1   Restarting (1) 9 seconds ago
vitals-web-1   Up 35 seconds (unhealthy)
$ curl localhost:8080
web: all patients stable
```

The "healthy" one keeps dying, and the "unhealthy" one works. Compose got both of them upside down.

## Patient 1: api, the restart loop

```
$ docker compose logs api
WARN[0000] The "API_PORT" variable is not set. Defaulting to a blank string.
api-1  | api: config error: PORT is not set
api-1  | api: config error: PORT is not set
api-1  | api: config error: PORT is not set
api-1  | api: config error: PORT is not set
api-1  | api: config error: PORT is not set
api-1  | api: config error: PORT is not set
api-1  | api: config error: PORT is not set
api-1  | api: config error: PORT is not set
api-1  | api: config error: PORT is not set
api-1  | api: config error: PORT is not set
$ docker inspect --format '{{.RestartCount}}' vitals-api-1
10
```

`Restarting (1)`: the container keeps exiting, and `1` is its exit code (Episode 2). One container keeps one log, so every life adds the same last words: `PORT is not set`. Docker has brought it back 10 times, because of its restart policy, `restart: unless-stopped`. Docker's docs on `always`: "Always restart the container if it stops." `unless-stopped` does the same, but once you stop the container yourself, it stays stopped, even when Docker restarts. Without a restart policy, the same app would just say `Exited (1)`, which is easy to spot. The policy turns a crash into a loop that looks alive.

**How fast does it come back?** Docker waits before every restart, and doubles the wait each time, until it reaches one minute. Measured on a container that crashed at once:

| Restart | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 and after |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Wait (s) | 0.10 | 0.20 | 0.42 | 0.82 | 1.62 | 3.23 | 6.43 | 12.82 | 25.62 | 51.23 | 60.02 |

Docker's code has the same numbers: it starts at 100 ms, doubles, and stops at one minute.

**The 10 seconds in Docker's docs.** Docker's docs say: "A restart policy only takes effect after a container starts successfully. In this case, starting successfully means that the container is up for at least 10 seconds and Docker has started monitoring it." But `api` never lived 10 seconds, and Docker restarted it 10 times in a minute. In Docker's code, those 10 seconds decide something else: a container that ran for 10 seconds or more starts the waits again from 0.1 s. Measured: a container that crashed after 11 seconds was restarted after about 0.1 s, every time. One that crashed after 5 seconds waited twice as long each time, like `api`.

**Why did `--wait` call it healthy?** `api` has no health check. For a service without one, `--wait` accepts "running". Compose looks twice a second (a 500 ms timer in Compose's code), and right after every restart, `api` is running for a moment. Compose's code says so, in a comment: "running_or_healthy accepts a running container without a healthcheck: checked right after it starts, one that exits at once would pass."

**The cause** was on screen from the first command: `The "API_PORT" variable is not set`. In `compose.yaml`, `api` gets its port from that variable:

```yaml
    environment:
      ROLE: api
      PORT: ${API_PORT}
```

Compose reads variables like this from your shell, or from a `.env` file. Compose's docs: "The `.env` file should be placed at the root of the project directory next to your `compose.yaml` file."

```
$ ls -a
.  ..  .env.example  .gitignore  README.md  SOLUTION.md  app.py  compose.yaml
$ cat .gitignore
# your real settings stay on your computer, never in git
.env
```

There's only `.env.example`. That's normal: `.env` holds each computer's own settings, often passwords, so `.gitignore` keeps it out of git. Every fresh clone, and every CI runner, starts without one.

**The fix:**

```
$ cp .env.example .env
$ docker compose up -d
[+] up 2/2
 ✔ Container vitals-web-1 Running                                                               0.0s
 ✔ Container vitals-api-1 Started                                                               0.1s
$ docker compose logs api
api-1  | api: listening on port 9000
```

The warning is gone, and `api` listens on port 9000. Its `PORT` changed, so `up` replaced the container: the new one's log has one line.

In CI, create `.env` in a step before `up` (from your CI's secrets, for example), or set `API_PORT` in the job's environment. Compose's docs put "Variables from your shell environment" first, ahead of `.env`.

## Patient 2: web, the lying health check

```
$ docker compose ps --format "table {{.Name}}\t{{.Status}}"
NAME           STATUS
vitals-api-1   Up 8 seconds
vitals-web-1   Up About a minute (unhealthy)
$ docker inspect --format '{{.RestartCount}}' vitals-web-1
0
```

Unhealthy for over a minute, with the same restart policy, and Docker restarted it zero times. A restart policy only acts when a container stops, and this one never stopped. Unhealthy is only a label: "When the health status of a container changes, a `health_status` event is generated with the new status." Docker doesn't restart, stop or kill an unhealthy container. (Kubernetes does: see below.)

So the app's logs won't help. Read the health log:

```
$ docker inspect --format '{{range .State.Health.Log}}{{.Output}}{{end}}' vitals-web-1
/bin/sh: 1: curl: not found
/bin/sh: 1: curl: not found
/bin/sh: 1: curl: not found
/bin/sh: 1: curl: not found
/bin/sh: 1: curl: not found
```

Docker keeps the last five results, and all five say `curl: not found`. Here's the check:

```yaml
    healthcheck:
      test: curl -f http://localhost:8080/health || exit 1
      interval: 5s
      timeout: 3s
      retries: 3
```

A health check doesn't run on your computer. Docker's docs: "check container health by running a command inside the container". It runs with the container's own programs, and `python:3.12-slim` has no `curl` (in Episode 8, we had to install it). This check copies the example in Docker's own docs, `CMD curl -f http://localhost/ || exit 1`, which only works in an image that has `curl`. `|| exit 1` turns any failure into exit code 1. Docker's docs: "1: unhealthy - the container isn't working correctly".

**Fix 1:** use a program the image has: Python. Change the `test:` line to:

```yaml
      test: ["CMD", "python", "-c", "import urllib.request; urllib.request.urlopen('http://localhost:8080/health')"]
```

The list form runs Python directly, with no shell. If Python can't fetch the page, it ends with an error, and exits with 1.

```
$ docker compose up -d
[+] up 2/2
 ✔ Container vitals-api-1 Running                                                               0.0s
 ✔ Container vitals-web-1 Started                                                               3.2s
```

Twenty seconds later:

```
$ docker compose ps --format "table {{.Name}}\t{{.Status}}"
NAME           STATUS
vitals-api-1   Up 45 seconds
vitals-web-1   Up 20 seconds (unhealthy)
$ docker inspect --format '{{range .State.Health.Log}}{{.Output}}{{end}}' vitals-web-1
Traceback (most recent call last):
⋮
  File "/usr/local/lib/python3.12/urllib/request.py", line 1347, in do_open
    raise URLError(err)
urllib.error.URLError: <urlopen error [Errno 111] Connection refused>
```

Still unhealthy. The health log is a long Python error now (each result is two chained tracebacks): read its last line. `Connection refused`: nothing answered on port 8080. Yet `curl localhost:8080` works from your computer.

**Power tip: watch the check run.**

```
$ docker events --filter container=vitals-web-1 --format '{{.Action}}'
exec_create: python -c import urllib.request; urllib.request.urlopen('http://localhost:8080/health')
exec_start: python -c import urllib.request; urllib.request.urlopen('http://localhost:8080/health')
exec_die
exec_create: python -c import urllib.request; urllib.request.urlopen('http://localhost:8080/health')
exec_start: python -c import urllib.request; urllib.request.urlopen('http://localhost:8080/health')
exec_die
^C
```

Every 5 seconds (`interval: 5s`), Docker starts that exact command inside the container, like a `docker exec`: `exec_create`, `exec_start`, and `exec_die` when it ends. Press Ctrl+C to stop watching.

Inside the container, `localhost` is the container itself, and the app listens on port 8000 there:

```
$ docker compose logs web
web-1  | web: listening on port 8000
```

`"8080:8000"` in `ports:` publishes it on port 8080 of your computer. Port 8080 exists on your computer, and nowhere inside the container.

**Fix 2:** check port 8000:

```yaml
      test: ["CMD", "python", "-c", "import urllib.request; urllib.request.urlopen('http://localhost:8000/health')"]
```

```
$ docker compose up -d --wait
[+] up 2/2
 ✔ Container vitals-api-1 Healthy                                                               3.7s
 ✔ Container vitals-web-1 Healthy                                                               8.7s
$ docker compose ps --format "table {{.Name}}\t{{.Status}}"
NAME           STATUS
vitals-api-1   Up About a minute
vitals-web-1   Up 8 seconds (healthy)
$ curl localhost:8080
web: all patients stable
```

Both `Healthy`, and this time `web` has earned it. `api`'s `Healthy` still only means "running": it has no check of its own.

## Bonus: an honest check for api

Add a check to `api`, under `restart: unless-stopped`. It uses port 9000, the port in `.env`:

```yaml
    healthcheck:
      test: ["CMD", "python", "-c", "import urllib.request; urllib.request.urlopen('http://localhost:9000/health')"]
      interval: 5s
      timeout: 3s
      retries: 3
```

```
$ docker compose up -d --wait
[+] up 2/2
 ✔ Container vitals-web-1 Healthy                                                               3.7s
 ✔ Container vitals-api-1 Healthy                                                               8.7s
$ docker compose ps --format "table {{.Name}}\t{{.Status}}"
NAME           STATUS
vitals-api-1   Up 7 seconds (healthy)
vitals-web-1   Up 21 seconds (healthy)
```

Both say `(healthy)` now. Break `api` again, from a clean start:

```
$ docker compose down
[+] down 3/3
 ✔ Container vitals-web-1 Removed                                                               3.1s
 ✔ Container vitals-api-1 Removed                                                               3.1s
 ✔ Network vitals_default Removed                                                               0.1s
$ mv .env .env.off
$ time docker compose up -d --wait
WARN[0000] The "API_PORT" variable is not set. Defaulting to a blank string.
[+] up 1/3
 ✔ Network vitals_default Created                                                               0.0s
 ⠦ Container vitals-web-1 Waiting                                                               1.7s
 ⠦ Container vitals-api-1 Waiting                                                               1.7s
container vitals-api-1 is unhealthy
docker compose up -d --wait  0.10s user 0.06s system 8% cpu 1.906 total
$ docker compose ps --format "table {{.Name}}\t{{.Status}}"
WARN[0000] The "API_PORT" variable is not set. Defaulting to a blank string.
NAME           STATUS
vitals-api-1   Restarting (1) Less than a second ago
vitals-web-1   Up 2 seconds (health: starting)
```

Under two seconds, and this time Compose names the right patient. (Three more runs took 1.76 s, 1.78 s and 1.85 s.) A container with a health check doesn't have to be caught in the act: when it stops, Docker marks it unhealthy at once. Docker's code says so: "unhealthy when the monitor has stopped for compatibility reasons".

Put it back:

```
$ mv .env.off .env
$ docker compose up -d --wait
[+] up 2/2
 ✔ Container vitals-web-1 Healthy                                                               0.6s
 ✔ Container vitals-api-1 Healthy                                                               5.6s
```

## Where you'll meet it at work

1. **CI with `docker compose up --wait`.** It trusts health checks. A service with no check passes while it's running, even in a restart loop. Give every service an honest check.
2. **`depends_on` with `condition: service_healthy`.** It trusts the same check. With `web`'s broken check and one more service that waits for `web`, Compose stopped with `dependency failed to start`, and the waiting service was never started.
3. **Kubernetes.** A container that keeps crashing shows `CrashLoopBackOff`: the same slowing restarts, on a bigger scale. The Kubernetes docs: "restarts them with an exponential backoff delay (10s, 20s, 40s, …), that is capped at 300 seconds (5 minutes)". And Kubernetes acts on a failing check. On a liveness probe: "If the command returns a non-zero value, the kubelet kills the container and restarts it." There, a check that lies doesn't just label your app: it restarts it, again and again.

## Next episode

Did you notice? `docker compose down` took about 3 seconds for each container. When Docker stops this app, it waits, and then kills it: `docker compose stop` took 3.2 s, and both containers exited with code 137. Episode 10: `docker stop` kills your app.

## The interview answer

> "The container is unhealthy, but the app works. Why?"

Because the health check isn't the app. It's a command Docker runs inside the container, with the container's own tools and the container's own ports. So I read the health log with `docker inspect`: `not found` means the tool isn't in the image, and `connection refused` means the wrong port. I fix the check, not the app. And I give every service an honest check, because `up --wait`, `depends_on` and Kubernetes all trust it.
