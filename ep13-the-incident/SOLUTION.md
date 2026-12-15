# Lab 13 — Solution

Measured on Docker Desktop for Mac (Docker Desktop 4.100.0, Docker Engine 29.9.3, Compose 5.7.1, Apple Silicon).

In the terminal blocks below, `$` marks a command, and `⋮` marks output left out. Your times, dates, IDs and addresses will be different. After a failed command, Docker Desktop also prints a hint about its AI assistant, Gordon: it's left out here.

## The post-mortem

| What the PR wanted | What broke | Found by | The fix |
|---|---|---|---|
| Run Redis as a normal user | User 1000 can't write Redis's data folder, `/data`: `Permission denied` | Logs | Delete `user: "1000"`. Redis's image already runs Redis as the `redis` user, not root |
| No password in the health check | Redis still asks for one, so the check gets `NOAUTH`, and fails without a word | Inside | Put the password back in the check |
| Cap web's memory | 16 MB is too little: the kernel kills `web`, with exit code 137 | Inspect | `mem_limit: 128m`. `web` uses about 41 MiB |
| Keep the app off the network | `expose` publishes nothing, so nothing can reach the app | Status | `ports`, on `127.0.0.1` only |
| A private network for the database | `web` stayed on `default`, so it can't find `redis` by name | Around | Put `web` on both networks |

**How we stop it next time:** start the app before merging. A pipeline can run one line, `docker compose up -d --build --wait && curl -fsS localhost:8013/health` (Bonus 2, below).

## Start

```
$ docker compose up -d --build
⋮
[+] up 6/6
 ✔ Image ward13-web         Built                                                               0.5s
 ✔ Volume ward13_redisdata  Created                                                             0.0s
 ✔ Network ward13_private   Created                                                             0.0s
 ✔ Network ward13_default   Created                                                             0.1s
 ✘ Container ward13-redis-1 Error dependency redis failed to start                              0.4s
 ✘ Container ward13-web-1   not started: condition "service_healthy" of service "redis" not met 0.1s
dependency failed to start: container ward13-redis-1 is unhealthy
```

`web` waits for Redis to be healthy. Its `depends_on` uses `condition: service_healthy`, and Compose's docs say that means the dependency is "expected to be "healthy" (as indicated by `healthcheck`) before starting a dependent service". Redis never gets there, so `web` is never started.

## Fault 1: Redis can't write its data (found by: logs)

```
$ docker compose ps -a --format "table {{.Name}}\t{{.Status}}\t{{.Ports}}"
NAME             STATUS                                  PORTS
ward13-redis-1   Restarting (1) Less than a second ago
ward13-web-1     Created
```

Redis is restarting, with exit code 1. Read its last words:

```
$ docker compose logs --tail 3 redis
redis-1  | 1:M 15 Dec 2026 06:46:54.881 * Running mode=standalone, port=6379.
redis-1  | 1:M 15 Dec 2026 06:46:54.881 * Server initialized
redis-1  | 1:M 15 Dec 2026 06:46:54.882 # Can't open or create append-only dir appendonlydir: Permis
sion denied
```

Redis can't create its append-only folder in `/data`. In this image, `/data` belongs to the `redis` user, and the PR runs Redis as user 1000 (EP06: permission denied).

The fix is to delete the line. Redis's official image doesn't run Redis as root anyway: its start script, `docker-entrypoint.sh`, starts as root only long enough to give `/data` to `redis`, then runs Redis as `redis`. You'll see the proof in a moment. In `compose.yaml`, the `redis` service now starts like this:

```yaml
  redis:
    image: redis:7-alpine
    command: redis-server --requirepass ${REDIS_PASSWORD} --appendonly yes
```

## Fault 2: a health check that fails in silence (found by: inside)

```
$ docker compose up -d
[+] up 2/2
 ✘ Container ward13-redis-1 Error dependency redis failed to start                             15.9s
 ✘ Container ward13-web-1   not started: condition "service_healthy" of service "redis" not...  0.0s
dependency failed to start: container ward13-redis-1 is unhealthy
```

The same error. But this time, Redis runs:

```
$ docker compose ps -a --format "table {{.Name}}\t{{.Status}}\t{{.Ports}}"
NAME             STATUS                      PORTS
ward13-redis-1   Up 17 seconds (unhealthy)   6379/tcp
ward13-web-1     Created
$ docker compose logs --tail 3 redis
redis-1  | 1:M 15 Dec 2026 06:46:59.962 * Creating AOF base file appendonly.aof.1.base.rdb on server
 start
redis-1  | 1:M 15 Dec 2026 06:46:59.964 * Creating AOF incr file appendonly.aof.1.incr.aof on server
 start
redis-1  | 1:M 15 Dec 2026 06:46:59.964 * Ready to accept connections tcp
```

Redis is `Ready to accept connections`, and still `unhealthy`. First, is it still safe without `user:`? Who runs Redis now, and who owns `/data`?

```
$ docker compose exec redis ps -o user,pid,args
USER     PID   COMMAND
redis        1 redis-server *:6379
root        25 ps -o user,pid,args
$ docker compose exec redis ls -ld /data
drwxr-xr-x    3 redis    redis         4096 Dec 15 06:49 /data
```

Redis runs as `redis`. (The `ps` command itself shows `root`: `docker compose exec` runs as the container's own user, and that's root. The image's start script is what drops Redis to `redis`.)

Now the health check. Docker keeps its last few results:

```
$ docker inspect --format '{{range .State.Health.Log}}exit {{.ExitCode}}: "{{.Output}}"{{println}}{{end}}' ward13-redis-1
exit 1: ""
exit 1: ""
exit 1: ""
```

`exit 1`, and no output at all. The check is `redis-cli ping | grep -q PONG`, and `grep -q` prints nothing: it only exits with 0 if it finds `PONG`, and 1 if it doesn't. So Redis's answer never reaches the log. Run the check's Redis command yourself, inside the container:

```
$ docker compose exec redis redis-cli ping
(error) NOAUTH Authentication required.
```

`NOAUTH`: Redis wants a password, because its own command starts it with `--requirepass`. The PR took the password out of the check, but not out of Redis. And why the `grep` in the check at all?

```
$ docker compose exec redis sh -c 'redis-cli ping; echo "exit code: $?"'
(error) NOAUTH Authentication required.
exit code: 0
```

`redis-cli` prints Redis's error, and still exits with 0. Without the `grep`, the check would pass. So put the password back, and keep the `grep`:

```yaml
    healthcheck:
      test: ["CMD-SHELL", "redis-cli -a ${REDIS_PASSWORD} --no-auth-warning ping | grep -q PONG"]
```

Compose fills in `${REDIS_PASSWORD}` from `.env`. `--no-auth-warning` turns off the warning `redis-cli` prints when you give it a password on the command line.

## Fault 3: killed in silence (found by: inspect)

```
$ docker compose up -d
[+] up 2/2
 ✔ Container ward13-redis-1 Healthy                                                             5.7s
 ✔ Container ward13-web-1   Started                                                             0.1s
$ curl localhost:8013
curl: (7) Failed to connect to localhost port 8013 after 0 ms: Couldn't connect to server
```

Redis is healthy now, and `web` started. (Without `--wait`, `up -d` doesn't wait for web's health check: EP09.) But nothing answers. About 20 seconds later:

```
$ docker compose ps -a --format "table {{.Name}}\t{{.Status}}\t{{.Ports}}"
NAME             STATUS                           PORTS
ward13-redis-1   Up 28 seconds (healthy)          6379/tcp
ward13-web-1     Restarting (137) 2 seconds ago
$ docker compose logs --tail 3 web
web-1  | spawned uWSGI master process (pid: 1)
web-1  | spawned uWSGI worker 1 (pid: 7, cores: 1)
web-1  | spawned uWSGI http 1 (pid: 8)
```

`web` is in a restart loop. If its status says `Up` and `(health: starting)` instead, you caught it in the second or two between kills: wait a few seconds, and run the status again.

Exit code 137 is 128 + 9: the container was killed with signal 9, `SIGKILL` (EP02). The logs stop right after uWSGI starts its processes, with no error: a program killed with `SIGKILL` gets no chance to write one. Ask Docker why:

```
$ docker inspect --format '{{.Name}}  exit={{.State.ExitCode}}  oom={{.State.OOMKilled}}' ward13-web-1
/ward13-web-1  exit=137  oom=true
```

`oom=true`: the kernel killed `web` for going over its memory limit, 16 MB (EP03). (If you see `exit=0  oom=false`, web was up between two kills: Docker clears both each time it starts the container again. Wait a few seconds, and run it again.) Don't guess a new limit. Give `web` room, then measure what it really uses (you'll do that below):

```yaml
    mem_limit: 128m
```

## Fault 4: no arrow (found by: status)

```
$ docker compose up -d
[+] up 2/2
 ✔ Container ward13-redis-1 Healthy                                                             0.1s
 ✔ Container ward13-web-1   Started                                                             0.1s
$ curl localhost:8013
curl: (7) Failed to connect to localhost port 8013 after 0 ms: Couldn't connect to server
```

The same error as before. Read the status:

```
$ docker compose ps -a --format "table {{.Name}}\t{{.Status}}\t{{.Ports}}"
NAME             STATUS                            PORTS
ward13-redis-1   Up 37 seconds (healthy)           6379/tcp
ward13-web-1     Up 2 seconds (health: starting)   5000/tcp
```

`web` is up. (Its health check says `starting`: a few seconds later, it says `unhealthy`, because of fault 5.) But the PORTS column says only `5000/tcp`. A published port has an arrow, like `127.0.0.1:8013->5000/tcp` (EP04). The PR swapped `ports` for `expose`, and `expose` publishes nothing. Compose's docs: "`expose` defines the (incoming) port or a range of ports that Compose exposes from the container." And: "These ports must be accessible to linked services and should not be published to the host machine."

To keep the app off the network, publish it on `127.0.0.1` only. Without an address in front, Docker publishes the port on every network your computer is on (EP04). In `web`, `expose` becomes:

```yaml
    ports:
      - "127.0.0.1:8013:5000"
```

## Fault 5: the database is out of reach (found by: around)

Start it:

```
$ docker compose up -d
[+] up 2/2
 ✔ Container ward13-redis-1 Healthy                                                             1.2s
 ✔ Container ward13-web-1   Started                                                             1.2s
```

Give uWSGI a few seconds to start, then open the page:

```
$ curl localhost:8013
<h1>Cannot reach the database</h1><pre>Error -2 connecting to redis:6379. Name does not resolve.</pr
e>
```

The page answers at last, with the app's own error: `Name does not resolve`. `web` can't find `redis` by name. Which networks is each container on?

```
$ docker ps --filter name=ward13 --format "table {{.Names}}\t{{.Networks}}"
NAMES            NETWORKS
ward13-web-1     ward13_default
ward13-redis-1   ward13_private
```

Containers find each other by name only on a network they share (EP05). `web` has no `networks:` line, so Compose put it on `default`. `redis` is only on `private`. From inside `web`, the name means nothing:

```
$ docker compose exec web getent hosts redis
```

`getent` found no address for `redis`, so it printed nothing.

The fix: put `web` on both networks. List `default` too: once a service has a `networks:` line, Compose connects it only to the networks listed. In `web`, after `restart: unless-stopped`:

```yaml
    restart: unless-stopped
    networks:
      - default
      - private
```

## Prove it

Start it, and this time wait for both health checks (EP09):

```
$ docker compose up -d --wait
[+] up 2/2
 ✔ Container ward13-redis-1 Healthy                                                             1.8s
 ✔ Container ward13-web-1   Healthy                                                             6.8s
```

The PORTS column has its arrow now, on `127.0.0.1` only:

```
$ docker compose ps -a --format "table {{.Name}}\t{{.Status}}\t{{.Ports}}"
NAME             STATUS                    PORTS
ward13-redis-1   Up 12 seconds (healthy)   6379/tcp
ward13-web-1     Up 7 seconds (healthy)    127.0.0.1:8013->5000/tcp
```

And `web` finds `redis`:

```
$ docker compose exec web getent hosts redis
172.20.0.2        redis  redis
```

Save a note. `curl -L` follows the app's redirect back to the page:

```
$ curl -L -d "note=Bed 4: sugar check at 2 AM" localhost:8013/add
    <h1>Ward 13 handover notes</h1>
    <form method="post" action="/add">
      <input name="note" placeholder="Type a note here">
      <button type="submit">Save</button>
    </form>
    <p>Notes in the database: 1</p>
    <ul><li>Bed 4: sugar check at 2 AM</li></ul>
    <p><small>Notes app version 2.0</small></p>
```

And measure the memory:

```
$ docker compose stats --no-stream --format "table {{.Name}}\t{{.MemUsage}}"
NAME             MEM USAGE / LIMIT
ward13-web-1     41.37MiB / 128MiB
ward13-redis-1   9.715MiB / 7.748GiB
```

`web` uses about 41 MiB, well under its 128 MiB. Redis has no limit, so its LIMIT column shows all the memory of Docker's Linux VM.

## Bonus 1: the password

```
$ docker inspect --format '{{.Config.Cmd}}' ward13-redis-1
[redis-server --requirepass ward13-lab-only --appendonly yes]
```

The PR took the password out of the health check, but it's still in Redis's own command, and anyone who can run `docker inspect` on this computer can read it. (This password was made up for the lab, so it's fine to show.)

## Bonus 2: the smoke test

A pipeline can run one line before merging: build, start, wait for every health check, then ask the app for its health page. Take the app down (the volume stays), and run it:

```
$ docker compose down
[+] down 4/4
 ✔ Container ward13-web-1   Removed                                                             1.2s
 ✔ Container ward13-redis-1 Removed                                                             0.2s
 ✔ Network ward13_default   Removed                                                             0.1s
 ✔ Network ward13_private   Removed                                                             0.1s
$ docker compose up -d --build --wait && curl -fsS localhost:8013/health
⋮
[+] up 5/5
 ✔ Image ward13-web         Built                                                               0.3s
 ✔ Network ward13_default   Created                                                             0.0s
 ✔ Network ward13_private   Created                                                             0.0s
 ✔ Container ward13-redis-1 Healthy                                                             6.3s
 ✔ Container ward13-web-1   Healthy                                                            11.3s
ok
$ curl localhost:8013
    <h1>Ward 13 handover notes</h1>
    <form method="post" action="/add">
      <input name="note" placeholder="Type a note here">
      <button type="submit">Save</button>
    </form>
    <p>Notes in the database: 1</p>
    <ul><li>Bed 4: sugar check at 2 AM</li></ul>
    <p><small>Notes app version 2.0</small></p>
```

`--wait` makes Compose fail if a service doesn't get healthy. `curl -f` fails if the page answers with an error, `-sS` hides curl's progress but still shows its errors, and `&&` runs `curl` only if Compose passed. The note is still there: `docker compose down` removed the containers and the networks, and kept the `ward13_redisdata` volume.

Now try it on Friday's file. Start from nothing, and put your fixes aside with `git stash` (your lab folder is part of a git clone):

```bash
docker compose down -v
git stash
```

```
$ docker compose up -d --build --wait && curl -fsS localhost:8013/health
⋮
[+] up 6/6
 ✔ Image ward13-web         Built                                                               0.4s
 ✔ Network ward13_private   Created                                                             0.0s
 ✔ Volume ward13_redisdata  Created                                                             0.0s
 ✔ Network ward13_default   Created                                                             0.0s
 ✘ Container ward13-redis-1 Error dependency redis failed to start                              1.2s
 ✘ Container ward13-web-1   not started: condition "service_healthy" of service "redis" not met 0.1s
dependency failed to start: container ward13-redis-1 is unhealthy
```

The same line stops at the first fault, and `curl` never runs. Bring your fixes back:

```bash
git stash pop
```

## Clean up

```
$ docker compose down -v
[+] down 5/5
 ✔ Container ward13-web-1   Removed                                                             1.2s
 ✔ Container ward13-redis-1 Removed                                                             0.1s
 ✔ Volume ward13_redisdata  Removed                                                             0.0s
 ✔ Network ward13_private   Removed                                                             0.2s
 ✔ Network ward13_default   Removed                                                             0.1s
```

Then remove the image Compose built:

```bash
docker image rm ward13-web
```

`redis:7-alpine` and `python:3.12-alpine` stay. If nothing else uses them: `docker image rm redis:7-alpine python:3.12-alpine`.

## Where you'll meet it at work

1. **A deploy, and several things break at once.** Start with "what changed?": the diff, the pull request, the release notes.
2. **One fault hides the next.** Fix one, run it again, and expect a new error. Each fix gets you one step further.
3. **The same error, a different cause.** Here, the first two starts failed with the same words, for two different reasons. Run the checks again after every fix.
4. **Hardening that's half done.** A normal user that can't write its own volume. A password taken out of one place, and left in another.
5. **A memory limit that's a guess.** Start with room, measure under real load, then set the limit.

## That's the series

This was the last episode of Docker Doctor. All thirteen labs are in [this repository](../README.md). Thank you for working through them.

## The interview answer

> "Production broke after a deploy. What do you do?"

First, what changed? I read the deploy's diff. Then I run the same checks, in order: status, logs, inspect, inside, around. I fix one fault at a time, and run it again after each fix, because one fault can hide the next. Then I prove the fix: the page loads, and the data survives a restart. I add a test to the pipeline, so it can't come back. And I write a blameless post-mortem: what broke, how we found it, and how we'll stop it next time.
