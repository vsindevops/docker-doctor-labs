# Lab 13 — The incident: one broken app, five problems

From **Docker Doctor, Episode 13**, the finale, on the [Systems and Signals](https://www.youtube.com/@systemsandsignals) YouTube channel. Try the lab first, then watch the episode.

## The story

Ward 13's night nurses keep their handover notes in a small web app. It's the notes app from Series 1:

- `web`: a small Python (Flask) app, run by uWSGI;
- `redis`: the database that keeps the notes.

On Friday at 6 PM, a pull request called **"Harden the notes app"** was approved and merged. It changed only `compose.yaml`: five small changes, and every one of them was a good idea.

1. Run Redis as a normal user, not root.
2. Take the password out of Redis's health check.
3. Cap the web app's memory.
4. Keep the app off the network.
5. Give the database its own private network.

On Saturday at 9 PM, the night shift opens the notes. Nothing loads.

Start the app. The first time, Docker also downloads two images and builds `web`, so it takes longer:

```bash
docker compose up -d --build
```

You'll see this (the build lines are left out, and your times will be different):

```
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

Docker Desktop may also print a hint about Gordon, its AI assistant. Try this lab without it.

Every one of the five changes broke something. Find all five, and fix each one.

**Safe by design.** Once it's fixed, the app listens only on `127.0.0.1`. The password in `.env` was made up for this lab. Nothing in this lab logs in anywhere, or pushes anything.

## The method: five checks, in order

| Check | What it tells you | The command |
|---|---|---|
| **1. Status** | Running, restarting or stopped; the exit code; the health; the published ports | `docker compose ps -a` |
| **2. Logs** | The program's own last words | `docker compose logs --tail 3 SERVICE` |
| **3. Inspect** | What Docker knows: the health check's results, and whether the kernel killed the container for using too much memory | `docker inspect CONTAINER` |
| **4. Inside** | What the app sees: run a command inside the running container | `docker compose exec SERVICE COMMAND` |
| **5. Around** | Which networks each container is on | `docker ps --filter name=ward13 --format "table {{.Names}}\t{{.Networks}}"` |

## Your mission

1. **Find all five faults,** one at a time. After each fix, run `docker compose up -d` again: one fault can hide the next.
2. **Keep the PR's ideas where you can.** Redis must still not run as root, `web` still gets a memory limit, the app stays off the network, and the database keeps its private network.
3. **Prove it.** `curl localhost:8013` shows the page. A note you save is still there after `docker compose down` and `docker compose up -d`. And `web` uses well under its memory limit.
4. **Write the post-mortem.** Fill in the chart below.
5. **Bonus 1: the password.** The PR took the password out of the health check. Where can anyone who runs `docker inspect` still read it?
6. **Bonus 2: the smoke test.** Write one command line that a pipeline could run before merging. It must pass on your fixed file, and fail on Friday's. To get Friday's file back for a moment, run `git stash`; `git stash pop` brings your fixes back.

## The chart to fill in (your post-mortem)

| What the PR wanted | What broke | Found by (which check?) | Your fix |
|---|---|---|---|
| Run Redis as a normal user | | | |
| No password in the health check | | | |
| Cap web's memory | | | |
| Keep the app off the network | | | |
| A private network for the database | | | |

Every post-mortem ends with one more question: how do we stop it next time? That's Bonus 2.

## Tools you'll need

```bash
docker compose ps -a --format "table {{.Name}}\t{{.Status}}\t{{.Ports}}"
docker compose logs --tail 3 redis
docker compose logs --tail 3 web
docker inspect --format '{{range .State.Health.Log}}exit {{.ExitCode}}: "{{.Output}}"{{println}}{{end}}' ward13-redis-1
docker inspect --format '{{.Name}}  exit={{.State.ExitCode}}  oom={{.State.OOMKilled}}' ward13-web-1
docker compose exec redis redis-cli ping
docker ps --filter name=ward13 --format "table {{.Names}}\t{{.Networks}}"
docker compose stats --no-stream --format "table {{.Name}}\t{{.MemUsage}}"
curl localhost:8013
curl -L -d "note=Bed 4: sugar check at 2 AM" localhost:8013/add
```

After you change `compose.yaml`, run `docker compose up -d` again.

## Hints (open one at a time)

<details>
<summary>Hint 1</summary>

Redis's log says `Permission denied`. Redis keeps its data in `/data`, and in this image, `/data` belongs to the `redis` user. Who does the PR run Redis as? And does Redis's image really run Redis as root? Delete the PR's line, start it again, and ask who runs Redis now: `docker compose exec redis ps -o user,pid,args`.
</details>

<details>
<summary>Hint 2</summary>

Redis is up, its log says it's ready, and it's still `unhealthy`. The health log says `exit 1`, with no output: `grep -q` prints nothing, so you can't see Redis's answer. Run the check's Redis command yourself, inside the container: `docker compose exec redis redis-cli ping`. Then read Redis's own `command:` in `compose.yaml`.
</details>

<details>
<summary>Hint 3</summary>

Exit code 137 is 128 + 9: the container was killed with signal 9, `SIGKILL`. A killed program can't write a last line, so the logs stop without an error. Ask Docker why, with the `oom=` command from the tools. (`web` is in a restart loop: for a second or two after each restart, its status says `Up` and Docker says `oom=false`. If you see that, run the commands again.) Then don't guess a new limit: give `web` room, and measure what it really uses with `docker compose stats`.
</details>

<details>
<summary>Hint 4</summary>

`web` runs, and `curl` still can't connect. Read the PORTS column in the status. A published port has an arrow, like `127.0.0.1:8013->5000/tcp`. Compose's docs say that `expose` ports "should not be published to the host machine". To keep the app on your computer only, publish it on `127.0.0.1`.
</details>

<details>
<summary>Hint 5</summary>

`Name does not resolve`: `web` can't find `redis` by name. Containers find each other by name only on a network they share. Which networks is each one on? A service with no `networks:` line is on the `default` network. Once a service has a `networks:` line, it's only on the networks listed there.
</details>

<details>
<summary>Hint 6</summary>

For Bonus 1: `docker inspect --format '{{.Config.Cmd}}' ward13-redis-1`. For Bonus 2: `docker compose up -d --wait` fails if a service doesn't get healthy. `curl -f` fails if the page answers with an error. Join them with `&&`, so `curl` runs only if Compose passed. The app has a health page: `localhost:8013/health`.
</details>

## Clean up

```bash
docker compose down -v
```

This removes both containers, both networks, and the `ward13_redisdata` volume with your notes. Then remove the image Compose built: `docker image rm ward13-web`. The `redis:7-alpine` and `python:3.12-alpine` images stay. If nothing else uses them, remove them too: `docker image rm redis:7-alpine python:3.12-alpine`.

The answers are in [SOLUTION.md](SOLUTION.md). Try first!
