# Lab 11 — The X-ray room is full

From **Docker Doctor, Episode 11** on the [Systems and Signals](https://www.youtube.com/@systemsandsignals) YouTube channel. Try the lab first, then watch the episode.

## The story

The hospital's `xray` app has one service, `scanner`. Every half second, the scanner saves a 100 KB scan to its scans disk, `/scans`. It keeps only the last 10 scans, and deletes the older ones. So the disk should never fill up.

Start the scanner:

```bash
docker compose up -d
```

Wait about 15 seconds. Then read its logs:

```bash
docker compose logs
```

You'll see something like this (`⋮` marks lines left out):

```
scanner-1  | Scan 1 saved.
scanner-1  | Scan 2 saved.
⋮
scanner-1  | Scan 21 saved.
scanner-1  | Scan 22 NOT saved: [Errno 28] No space left on device
scanner-1  | Scan 23 NOT saved: [Errno 28] No space left on device
scanner-1  | Scan 24 NOT saved: [Errno 28] No space left on device
```

Is your computer's disk full? Check:

```bash
df -h ~
```

Plenty of free space. Find out which disk is full, what filled it, and fix it for good.

**Safe by design.** The scans disk is a `tmpfs`: a 5 MB disk in memory, inside the container. It's the only disk this lab fills. It uses at most 5 MB of memory, and it goes away with the container. Your real disk is never touched.

## How to read a full disk

| Signal | The command | What it tells you |
|---|---|---|
| **Which disk is full** | `docker compose exec scanner df -h` | Every disk the container can see, one per line. The full one says `100%` |
| **What's on it** | `docker compose exec scanner ls -lh /scans` | Every file, with its size |
| **The files a program has open** | `docker compose exec scanner ls -l /proc/1/fd` | One link for each file that PID 1, the container's main process, has open. `(deleted)` means the name is gone, but the program still holds the file |
| **Docker's own disk** | `docker system df` | Space used by images, containers, volumes and build cache, and how much of it is reclaimable. It only reads: it deletes nothing |
| **Where Docker keeps the logs** | `docker info --format '{{.LoggingDriver}}'` | The log driver. Its docs say whether logs have a size limit by default |

## Your mission

1. **Find the disk.** Which disk is full? Prove that it isn't your computer's disk, or Docker's.
2. **Find what filled it.** The scanner keeps only 10 scans of 100 KB. So what's using the rest?
3. **Free the space while the scanner keeps running.** Try the obvious way first: delete the big file. Did `df` change? Explain why, with `/proc/1/fd`. Then free the space without restarting anything.
4. **Fix it for good,** without making the disk bigger. 30 seconds after your fix, `df -h /scans` must say under 25%, and `docker compose logs` must still show every scan.
5. **Bonus 1: log limits.** After your fix, Docker keeps the scanner's logs. Which log driver does your Docker use, and does it limit their size? Add limits to the `scanner` service, so that its logs can never take more than 3 files of 10 MB. Prove it with `docker inspect`.
6. **Bonus 2: Docker's own disk.** Run `docker system df`. How much could you reclaim, and from what? Don't prune anything: read Hint 5 first.

## The chart to fill in

| Try | `df -h /scans` | What's on `/scans` | 15 to 30 seconds later |
|---|---|---|---|
| As it came | | | |
| After deleting the big file | | | |
| After your Mission 3 fix | | | |
| After your Mission 4 fix | | | |

## Tools you'll need

```bash
docker compose exec scanner df -h
docker compose exec scanner df -h /scans
docker compose exec scanner ls -lh /scans
docker compose exec scanner ls -l /proc/1/fd
docker compose logs --tail 2
docker info --format '{{.LoggingDriver}}'
docker inspect --format '{{json .HostConfig.LogConfig}}' xray-scanner-1
docker system df
```

`docker compose exec scanner` runs a command inside the running scanner container. `app/` is shared into the container, read-only. After you change `compose.yaml`, run `docker compose up -d` again: Compose replaces the container, and the new one starts with an empty scans disk.

## Hints (open one at a time)

<details>
<summary>Hint 1</summary>

`df -h` inside the container lists every disk it can see, each with its own size and `Use%`. Find the one at `100%`. Then find where `compose.yaml` makes it.
</details>

<details>
<summary>Hint 2</summary>

Ten scans of 100 KB is about 1 MB. List every file on the full disk, with sizes. Then read `log()` in `app/scanner.py`: what goes into the log file? And where is `LOG_FILE` set?
</details>

<details>
<summary>Hint 3</summary>

`rm` removes a file's name. Linux keeps the file itself, and its space, until the last program that has it open closes it. `ls -l /proc/1/fd` lists the files PID 1 has open: look for `(deleted)`.
</details>

<details>
<summary>Hint 4</summary>

`truncate -s 0` followed by a file's path empties the file, even while a program holds it open, and its space comes back at once. Already deleted it? Its link in `/proc/1/fd` still leads to the file. For good: does the scanner need the log file at all? Look at what `log()` does when `LOG_FILE` isn't set.
</details>

<details>
<summary>Hint 5</summary>

For Bonus 1: in `compose.yaml`, a service's `logging:` block takes `options:`, such as `max-size` and `max-file`. For Bonus 2: every prune command prints a warning and asks before it deletes anything. Read it. `docker image prune -a` removes every image that no container uses, maybe including the one you'd need for a rollback. `--filter` narrows what a prune touches. And volumes hold data: never prune them without knowing what's inside.
</details>

## Clean up

```bash
docker compose down
```

This removes the container, its scans disk, and the network. It keeps the `python:3.12-slim` image, which Labs 08 to 10 use too.

The answers are in [SOLUTION.md](SOLUTION.md). Try first!
