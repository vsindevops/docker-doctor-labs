# Lab 09 — Two patients: a restart loop and a lying health check

From **Docker Doctor, Episode 9** on the [Systems and Signals](https://www.youtube.com/@systemsandsignals) YouTube channel. Try the lab first, then watch the episode.

## The story

The clinic's `vitals` app runs as two services from one `compose.yaml`: `api`, and `web` on port 8080. When all is well, both are healthy, and the website answers:

```
web: all patients stable
```

Start it the way a CI pipeline does, and wait until everything is healthy:

```bash
docker compose up -d --wait
```

After about 15 seconds, Compose gives up. One service is "healthy", and one is "unhealthy". Before you believe it, examine both patients.

## How to read a sick container

| Signal | The command | What it tells you |
|---|---|---|
| **The status** | `docker compose ps --format "table {{.Name}}\t{{.Status}}"` | `Restarting (1)`: it keeps dying, and the number is its exit code. `(unhealthy)`: its health check keeps failing |
| **The last words** | `docker compose logs api` | What the app printed before it died: one line for every life |
| **The restart count** | `docker inspect --format '{{.RestartCount}}' vitals-api-1` | How many times Docker has brought it back |
| **The health log** | `docker inspect --format '{{range .State.Health.Log}}{{.Output}}{{end}}' vitals-web-1` | What the health check itself printed, in its last five runs |

## Your mission

1. **Stop the restart loop.** `api` must start, and stay up. Don't change `app.py`.
2. **Make `web` healthy, honestly.** The app is fine, so don't change `app.py`, don't install anything into the image, and keep the health check.
3. **Prove it.** `docker compose up -d --wait` must say `Healthy` for both, and `curl localhost:8080` must answer.
4. **Bonus.** `api` has no health check, so its `Healthy` only means "it was running when Compose looked". Give `api` an honest check of its own. Then break `api` again on purpose, from a clean start. If you fixed it with a `.env` file:
   ```bash
   docker compose down
   mv .env .env.off
   time docker compose up -d --wait
   ```
   How long did Compose need to fail, and which patient did it name this time? Put the file back with `mv .env.off .env`.

## The chart to fill in

| Patient | What Compose says | The truth | The clue | The cause | The fix |
|---|---|---|---|---|---|
| `api` | | | | | |
| `web` | | | | | |

## Tools you'll need

```bash
docker compose ps --format "table {{.Name}}\t{{.Status}}"
curl localhost:8080
docker compose logs api
docker inspect --format '{{.RestartCount}}' vitals-api-1
docker inspect --format '{{range .State.Health.Log}}{{.Output}}{{end}}' vitals-web-1
docker events --filter container=vitals-web-1 --format '{{.Action}}'
ls -a
```

`docker events` prints what happens to the container, live, until you press Ctrl+C. After you change `compose.yaml` or `.env`, run `docker compose up -d` again: Compose recreates every service whose settings changed.

## Hints (open one at a time)

<details>
<summary>Hint 1</summary>

Read the very first line Compose prints, before the progress. Then look for it again in the other Compose commands you run.
</details>

<details>
<summary>Hint 2</summary>

`${API_PORT}` in `compose.yaml` is a variable. Compose reads it from your shell, or from a file called `.env` next to `compose.yaml`. `ls -a` shows hidden files. If the file isn't there, read `.gitignore`: why would it be missing from a fresh copy?
</details>

<details>
<summary>Hint 3</summary>

Docker never restarts a container just because it's unhealthy. The app's logs won't tell you why the check fails: read the **health log**.
</details>

<details>
<summary>Hint 4</summary>

A health check is a command that Docker runs **inside** the container, with the programs the image has. `python:3.12-slim` has Python, and not much else. Python can fetch a page with nothing extra installed: `python -c "import urllib.request; urllib.request.urlopen('http://localhost:PORT/health')"`. It exits with 0 when the page answers, and with 1 when it doesn't. In `compose.yaml`, write the check as a list: `["CMD", "python", "-c", "…"]`.
</details>

<details>
<summary>Hint 5</summary>

Inside the container, `localhost` is the container itself, not your computer. Which port does the app listen on in there? `docker compose logs web` tells you.
</details>

## Clean up

```bash
docker compose down
```

This removes both containers and the network. It keeps the `python:3.12-slim` image, which Lab 08 uses too. Your `.env` stays in the folder, and `.gitignore` keeps it out of git.

The answers are in [SOLUTION.md](SOLUTION.md). Try first!
