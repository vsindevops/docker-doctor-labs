# Lab 10 — The night shift that never hands over

From **Docker Doctor, Episode 10** on the [Systems and Signals](https://www.youtube.com/@systemsandsignals) YouTube channel. Try the lab first, then watch the episode.

## The story

The hospital's `nightshift` app has one service, `nurse`. Every 2 seconds, the nurse checks the beds. When the shift ends, the nurse must write a handover for the next shift. The `finally` block at the end of `app/app.py` does that, however the shift ends.

If you have Python 3, try it on your own computer first. Run it, wait for two rounds, then press Ctrl+C:

```bash
python3 app/app.py
```

```
Night shift started. Checking the beds every 2 seconds.
Round 1: all beds checked
Round 2: all beds checked
^C
Handover: all beds fine after round 2. Shift over.
```

The handover is there. Now run the same app in Docker. Start the shift:

```bash
docker compose up -d
```

Wait about 10 seconds. Then end the shift, and time it:

```bash
time docker compose stop
```

It takes seconds, not a moment. Read the logs:

```bash
docker compose logs
```

The rounds are there. The handover isn't. Find out who killed the nurse, and fix it.

## How to read a stopped container

| Signal | The command | What it tells you |
|---|---|---|
| **How long the stop took** | `time docker compose stop` | A clean stop takes a fraction of a second. A stop that takes the full wait means Docker had to kill the app |
| **The exit code** | `docker compose ps -a --format "table {{.Name}}\t{{.Status}}"` | `Exited (0)`: the app ended by itself. Over 128: a signal ended it. Take away 128 to get the signal's number |
| **Out of memory?** | `docker inspect --format '{{.State.OOMKilled}}' nightshift-nurse-1` | `true`: the kernel killed it for using too much memory (Episode 3). `false`: something else did |
| **The signals Docker sent** | `docker events`, with `--filter event=kill` (the full command is below) | Every signal Docker sent the container, and when |
| **A signal's name** | `kill -l 15` | Turns a signal's number into its name |
| **Who is PID 1** | `docker compose top` | The processes inside the container. The first one is PID 1, the container's main process |

How long is "the full wait"? Docker's docs say 10 seconds for Linux containers. Docker Desktop for Mac waited about 3 seconds when we measured it. Measure yours.

## Your mission

1. **Name the killer.** Prove how the shift really ended: how long the stop took, the exit code, whether it ran out of memory, and which signals Docker sent, in which order.
2. **Find PID 1.** Which process did Docker's first signal go to? Did the nurse ever hear it?
3. **Fix it.** `time docker compose stop` must take under 1 second, the status must say `Exited (0)`, and the logs must end with the handover. Keep the 2-second rounds and the `finally` block.
4. **Bonus.** Sometimes you can't change the app. Undo your change to `app.py`, keep your fix in `start.sh`, and add one line to the `nurse` service in `compose.yaml`:
   ```yaml
       init: true
   ```
   Run `docker compose up -d`, wait a few seconds, and stop it again. Before you measure, guess: how long will the stop take, what will the exit code be, and will the handover be there? Is fast the same as clean?

## The chart to fill in

| Try | PID 1 | The stop took | Exit code | Handover? |
|---|---|---|---|---|
| As it came | | | | |
| After your first change | | | | |
| After your last change | | | | |
| Bonus: `init: true` | | | | |

## Tools you'll need

```bash
time docker compose stop
docker compose start
docker compose restart
docker compose logs --tail 2
docker compose ps -a --format "table {{.Name}}\t{{.Status}}"
docker inspect --format '{{.State.OOMKilled}}' nightshift-nurse-1
docker events --since 1m --until 0s --filter container=nightshift-nurse-1 \
  --filter event=kill --format '{{.Time}} {{.Action}} {{.Actor.Attributes.signal}}'
kill -l 15
docker compose top
```

`app/` is shared into the container, read-only. So after you change a file in `app/`, `docker compose restart` runs your new code, with no rebuild. If the container is stopped, `docker compose start` does the same. After you change `compose.yaml`, run `docker compose up -d` again.

`docker events` with `--since 1m --until 0s` lists what happened to the container in the last minute, and returns at once. The first column is the time, in seconds. `kill -l` also works on an exit code over 128: try `kill -l 137`.

`docker compose top` shows each process's number as the machine that runs Docker sees it. Inside the container, the first one is PID 1.

## Hints (open one at a time)

<details>
<summary>Hint 1</summary>

Run the `docker events` command right after a stop. Two lines, two signals: turn their numbers into names with `kill -l`. How far apart are they? And what's 128 plus the second number?
</details>

<details>
<summary>Hint 2</summary>

Docker sends its polite signal to one process only: the container's PID 1. Which process is that? Read the PID and PPID columns of `docker compose top`: which process is the other one's parent?
</details>

<details>
<summary>Hint 3</summary>

A shell runs a command as its child, and waits for it. It doesn't pass Docker's signal on. The shell's `exec` runs a command in the shell's place instead: the same process, now running the new program.
</details>

<details>
<summary>Hint 4</summary>

Python is PID 1 now, and the stop still takes the full wait? PID 1 is special. Linux only delivers a signal to PID 1 if PID 1 has a handler for it (`KILL` always gets through). Python sets up a handler for Ctrl+C (`SIGINT`), and none for `SIGTERM`. Python's `signal` module can add one: `signal.signal(signal.SIGTERM, your_function)`.
</details>

<details>
<summary>Hint 5</summary>

Your handler doesn't need to write the handover: the `finally` block does that. Just leave the loop the normal way, so that `finally` runs. `sys.exit(0)` does exactly that.
</details>

## Clean up

```bash
docker compose down
```

This removes the container and the network. It keeps the `python:3.12-slim` image, which Labs 08 and 09 use too.

The answers are in [SOLUTION.md](SOLUTION.md). Try first!
