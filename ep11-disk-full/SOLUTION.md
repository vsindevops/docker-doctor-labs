# Lab 11 — Solution

Measured on Docker Desktop for Mac (Docker Desktop 4.100.0, Docker Engine 29.9.3, Compose 5.7.1, Apple Silicon).

In the terminal blocks below, `$` marks a command, and `⋮` marks output left out. Your sizes, scan numbers, timestamps and `pipe:[…]` numbers will be different.

## What a full disk really means

| You see | It really means |
|---|---|
| `No space left on device` (`Errno 28`) | One filesystem is full. The message names the error, not the disk |
| Your computer has plenty of free space | A container sees several disks. Check each one, from inside |
| `rm` worked, but `df` didn't move | A program still has the file open. Its space comes back when the last program closes it |
| `(deleted)` in `/proc/<pid>/fd` | That's the file: the name is gone, the data isn't |

## The chart

| Try | `df -h /scans` | What's on `/scans` | Later |
|---|---|---|---|
| As it came | 100% | 10 scans of 98K, and `scanner.log` at 4.1M | still 100% |
| After `rm /scans/scanner.log` | 100% | 10 scans. The log has no name, but PID 1 still holds it | 100% |
| After `truncate -s 0 /proc/1/fd/3` | 26% | 10 scans, and the emptied log, growing again | 100% after 15 s |
| After removing `LOG_FILE` | 20% | 10 scans | 20% after 30 s |

## Start the scanner

```
$ docker compose up -d
[+] up 2/2
 ✔ Network xray_default     Created                                                             0.0s
 ✔ Container xray-scanner-1 Started                                                             0.1s
```

13 seconds later, every line of the log:

```
$ docker compose logs
scanner-1  | Scan 1 saved.
scanner-1  | Scan 2 saved.
⋮
scanner-1  | Scan 21 saved.
scanner-1  | Scan 22 NOT saved: [Errno 28] No space left on device
scanner-1  | Scan 23 NOT saved: [Errno 28] No space left on device
scanner-1  | Scan 24 NOT saved: [Errno 28] No space left on device
```

Scan 22 couldn't be saved: `[Errno 28] No space left on device`. Errno 28 is `ENOSPC`, Linux's error for a full filesystem. The Linux manual, errno(3): "ENOSPC No space left on device (POSIX.1-2001)." The message names the error, not the disk.

Your computer isn't full:

```
$ df -h ~
Filesystem      Size  Used Avail Use% Mounted on
/dev/disk3s1s1  927G  553G  374G  60% /
```

## Clue 1: which disk?

```
$ docker compose exec scanner df -h
Filesystem            Size  Used Avail Use% Mounted on
overlay               911G   13G  852G   2% /
tmpfs                  64M     0   64M   0% /dev
shm                    64M     0   64M   0% /dev/shm
/run/host_mark/Users  927G  553G  374G  60% /app
tmpfs                 5.0M  5.0M   16K 100% /scans
/dev/vda1             911G   13G  852G   2% /etc/hosts
tmpfs                 4.0K     0  4.0K   0% /proc/scsi
```

Each line is a separate filesystem that the container can see:

- `overlay`, at `/`: the container's own files. It shows the same numbers as `/dev/vda1`, the disk of Docker Desktop's Linux VM. That's Docker's own disk: 2% used.
- `/run/host_mark/Users`, at `/app`: your Mac's disk, shared in by `./app:/app:ro`. The same numbers as `df -h ~`.
- `tmpfs`, at `/scans`: 5.0M, 100% used. That's the full one.

`compose.yaml` makes it, on purpose:

```yaml
name: xray

services:
  scanner:
    image: python:3.12-slim
    command: python /app/scanner.py
    environment:
      LOG_FILE: /scans/scanner.log
    volumes:
      - ./app:/app:ro
      - type: tmpfs           # the scans disk: 5 MB, in memory
        target: /scans
        tmpfs:
          size: 5m
```

A tmpfs is a disk in memory. Docker's docs: "a tmpfs mount is temporary, and only persisted in the host memory." `size: 5m` caps it at 5 MB.

## Clue 2: what filled it?

```
$ docker compose exec scanner ls -lh /scans
total 5.0M
-rw-r--r-- 1 root root  98K Dec 13 15:53 scan-0012.raw
-rw-r--r-- 1 root root  98K Dec 13 15:53 scan-0013.raw
-rw-r--r-- 1 root root  98K Dec 13 15:53 scan-0014.raw
-rw-r--r-- 1 root root  98K Dec 13 15:53 scan-0015.raw
-rw-r--r-- 1 root root  98K Dec 13 15:53 scan-0016.raw
-rw-r--r-- 1 root root  98K Dec 13 15:53 scan-0017.raw
-rw-r--r-- 1 root root  98K Dec 13 15:53 scan-0018.raw
-rw-r--r-- 1 root root  98K Dec 13 15:53 scan-0019.raw
-rw-r--r-- 1 root root  98K Dec 13 15:53 scan-0020.raw
-rw-r--r-- 1 root root  98K Dec 13 15:53 scan-0021.raw
-rw-r--r-- 1 root root 4.1M Dec 13 15:53 scanner.log
```

Ten scans of 98K: about 1 MB, as planned. And `scanner.log`: 4.1M. `compose.yaml` sets `LOG_FILE: /scans/scanner.log`, and `app/scanner.py` writes a long line there for every scan:

```python
⋮
def log(line, debug=""):
    print(line, flush=True)              # the short line: docker compose logs
    if log_file:                         # the long line, for debugging: the log file
        try:
            log_file.write(f"{time.strftime('%H:%M:%S')} {line} {debug}\n")
            log_file.flush()
        except OSError:
            pass
⋮
    log(f"Scan {n} saved.", debug="data=" + scan.hex())
⋮
```

The long line holds the whole scan as text: `scan.hex()` turns 100,000 bytes into 200,000 characters. Two lines a second, each twice the size of a scan.

## The trap: rm doesn't free the space

```
$ docker compose exec scanner rm /scans/scanner.log
$ docker compose exec scanner df -h /scans
Filesystem      Size  Used Avail Use% Mounted on
tmpfs           5.0M  5.0M   16K 100% /scans
```

Still 100%. Who has the file open?

```
$ docker compose exec scanner ls -l /proc/1/fd
total 0
lrwx------ 1 root root 64 Dec 13 15:53 0 -> /dev/null
l-wx------ 1 root root 64 Dec 13 15:53 1 -> 'pipe:[97587]'
l-wx------ 1 root root 64 Dec 13 15:53 2 -> 'pipe:[97588]'
l-wx------ 1 root root 64 Dec 13 15:53 3 -> '/scans/scanner.log (deleted)'
```

`/proc/1/fd` has one link for each file that process 1 has open. Process 1 is the container's main process: `python /app/scanner.py`. Link `3` points to `/scans/scanner.log (deleted)`. `rm` removed the name, not the file. The Linux manual, unlink(2): "If the name was the last link to a file but any processes still have the file open, the file will remain in existence until the last file descriptor referring to it is closed."

So the space comes back only when the scanner closes the file, or when the file is emptied.

## Mission 3: free the space while it runs

Empty the file instead of deleting it. The name is gone, but its link in `/proc/1/fd` still leads to the file:

```
$ docker compose exec scanner truncate -s 0 /proc/1/fd/3
$ docker compose exec scanner df -h /scans
Filesystem      Size  Used Avail Use% Mounted on
tmpfs           5.0M  1.3M  3.8M  26% /scans
```

26% at once, with the scanner still running. 15 seconds after the `truncate`:

```
$ docker compose exec scanner df -h /scans
Filesystem      Size  Used Avail Use% Mounted on
tmpfs           5.0M  5.0M     0 100% /scans
```

Full again: the scanner kept writing. `truncate` is a band-aid. If you haven't deleted the log yet, `truncate -s 0 /scans/scanner.log` does the same, by name. Measured on a fresh start of the lab: 100%, then 24% at once, then 99% 15 seconds later.

## Mission 4: fix it for good

The scanner already prints every line for `docker compose logs`, with `print(line, flush=True)`. It opens a log file only when `LOG_FILE` is set. So the log file was extra. Delete the two `environment` lines from `compose.yaml`. Both of them: if you delete only the `LOG_FILE` line, the empty `environment:` makes Compose refuse the file with `services.scanner.environment must be a mapping`.

```yaml
name: xray

services:
  scanner:
    image: python:3.12-slim
    command: python /app/scanner.py
    volumes:
      - ./app:/app:ro
      - type: tmpfs           # the scans disk: 5 MB, in memory
        target: /scans
        tmpfs:
          size: 5m
```

```
$ docker compose up -d
[+] up 1/1
 ✔ Container xray-scanner-1 Started                                                             0.3s
```

Compose saw the change and replaced the container. Compose's docs: "If there are existing containers for a service, and the service's configuration or image was changed after the container's creation, `docker compose up` picks up the changes by stopping and recreating the containers". The old scanner stopped at once on Docker's `TERM` (its `end_shift` handler, from Lab 10), and let go of the deleted log. The new container starts with an empty scans disk. Docker's docs: "When the container stops, the tmpfs mount is removed, and files written there won't be persisted."

30 seconds later:

```
$ docker compose exec scanner df -h /scans
Filesystem      Size  Used Avail Use% Mounted on
tmpfs           5.0M 1000K  4.1M  20% /scans
$ docker compose exec scanner ls /scans
scan-0056.raw  scan-0058.raw  scan-0060.raw  scan-0062.raw  scan-0064.raw
scan-0057.raw  scan-0059.raw  scan-0061.raw  scan-0063.raw  scan-0065.raw
$ docker compose logs --tail 2
scanner-1  | Scan 70 saved.
scanner-1  | Scan 71 saved.
```

20%: ten scans, no log file, and every scan still shows in `docker compose logs`. The broken version was full within 13 seconds.

## Bonus 1: log limits

Now Docker keeps the scanner's logs. Docker's docs: "By default, Docker captures the standard output (and standard error) of all your containers, and writes them in files using the JSON format." Which log driver does yours use?

```
$ docker info --format '{{.LoggingDriver}}'
local
```

- **`local`**, as on our Mac. Docker's docs: "By default, the `local` driver preserves 100MB of log messages per container and uses automatic compression to reduce the size on disk."
- **`json-file`**, the default on a Linux server: "If you don't specify a logging driver, the default is `json-file`." Its `max-size` "Defaults to -1 (unlimited)": one chatty container can fill the disk.

Set limits for the service, whatever the driver:

```yaml
name: xray

services:
  scanner:
    image: python:3.12-slim
    command: python /app/scanner.py
    volumes:
      - ./app:/app:ro
      - type: tmpfs           # the scans disk: 5 MB, in memory
        target: /scans
        tmpfs:
          size: 5m
    logging:
      options:
        max-size: "10m"
        max-file: "3"
```

```
$ docker compose up -d
[+] up 1/1
 ✔ Container xray-scanner-1 Started                                                             0.4s
$ docker inspect --format '{{json .HostConfig.LogConfig}}' xray-scanner-1
{"Type":"local","Config":{"max-file":"3","max-size":"10m"}}
```

At most 3 files of 10 MB. Docker's docs, for `max-file`: "If rolling the logs creates excess files, the oldest file is removed." You can set default limits for the whole engine instead, with `log-opts` in `daemon.json`. But "Existing containers don't use the new logging configuration automatically.": they keep their old settings until they're recreated.

The official `nginx` image doesn't write log files at all. Its log files are links to standard output and standard error, so Docker collects them:

```
$ docker run --rm nginx ls -l /var/log/nginx
total 0
lrwxrwxrwx 1 root root 11 Aug  5 00:21 access.log -> /dev/stdout
lrwxrwxrwx 1 root root 11 Aug  5 00:21 error.log -> /dev/stderr
```

`--rm` removes this throwaway container when it exits. If you don't have the `nginx` image yet, Docker pulls it first.

## Bonus 2: Docker's own disk

```
$ docker system df
TYPE            TOTAL     ACTIVE    SIZE      RECLAIMABLE
Images          27        6         7.173GB   2.382GB (33%)
Containers      8         4         1.237GB   1.232GB (99%)
Local Volumes   38        3         2.899GB   226.3MB (7%)
Build Cache     244       0         1.291GB   546.8MB
```

These are our Mac's numbers at the time. `RECLAIMABLE` is space that no container is using: images with no container, stopped containers, and volumes that no container uses (Docker Engine's code, `daemon/disk_usage.go`). Docker keeps it all until you ask. Docker's docs: "Docker takes a conservative approach to cleaning up unused objects (often referred to as "garbage collection"), such as images, containers, volumes, networks, and build cache. These objects are generally not removed unless you explicitly ask Docker to do so."

The prune commands remove them. Each one shows a warning and asks first. Read it before you answer `y`:

| Command | Its warning |
|---|---|
| `docker container prune` | `WARNING! This will remove all stopped containers.` |
| `docker image prune` | `WARNING! This will remove all dangling images.` |
| `docker image prune -a` | `WARNING! This will remove all images without at least one container associated to them.` |
| `docker volume prune` | `WARNING! This will remove anonymous local volumes not used by at least one container.` |
| `docker builder prune` | `WARNING! This will remove all dangling build cache.` |
| `docker system prune` | `WARNING! This will remove:` all stopped containers, all networks not used by at least one container, all dangling images, and unused build cache |

- `-f` skips the question. Don't use it until you've read the question at least once.
- `--filter` narrows a prune. Docker's docs: `docker image prune -a --filter "until=24h"` only considers images created more than 24 hours ago.
- `docker image prune -a` also removes the image of the version you just replaced: your rollback.
- Volumes hold data. Docker's docs: "Volumes are never removed automatically, because to do so could destroy data."
- Never delete files under `/var/lib/docker` by hand. Docker's docs: "Don't directly manipulate any files or directories within `/var/lib/docker/`. These files and directories are managed by Docker."
- On a Mac, Docker Desktop keeps all of this in one disk image file. In Docker Desktop's **Settings**, **Resources**, then **Advanced** shows where it is and how big it is, and the **Disk usage limit** caps it.

Clean up:

```
$ docker compose down
[+] down 2/2
 ✔ Container xray-scanner-1 Removed                                                             0.1s
 ✔ Network xray_default     Removed                                                             0.1s
```

## Where you'll meet it at work

1. **A log file inside the container.** It grows until its disk is full: the container's own layer, a volume, or a small disk like this one. Log to standard output, and set log limits.
2. **Deleted, but still open.** Someone deletes a huge log on a server, and `df` doesn't move. On a Linux server, `sudo lsof +L1` lists open files that have been deleted. Empty them with `truncate -s 0`, or restart the program that holds them.
3. **Old images after every deploy.** Each release pulls a new image, and the old ones stay until you remove them.
4. **`docker run` without `--rm`.** Every run leaves a stopped container behind.
5. **Build cache on build machines.** `docker builder prune` removes it, after its own warning.

## Next episode

Episode 12: the image won't pull, or won't push. We read what the error is really telling us.

## The interview answer

> "Your Docker host's disk is full. What do you do, safely?"

First, `df -h`, to find which filesystem is full. If it's Docker's (`/var/lib/docker` on a Linux server), `docker system df` shows where the space went: images, containers, volumes, build cache. I look for huge container logs, and for deleted files that are still open (`lsof +L1`): I empty those with `truncate`, or restart the program. Then I free space with targeted prunes, with `--filter` where I can, and I read every warning: `image prune -a` can remove my rollback image, and volumes hold data, so I never prune them without a backup. I never delete files in `/var/lib/docker` by hand. Then I fix the cause: log limits (`max-size`, `max-file`), `--rm` for one-off containers, and regular cleanup of old images.
