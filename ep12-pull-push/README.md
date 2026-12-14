# Lab 12 — The night pharmacy can't get its image

From **Docker Doctor, Episode 12** on the [Systems and Signals](https://www.youtube.com/@systemsandsignals) YouTube channel. Try the lab first, then watch the episode.

## The story

The hospital's night pharmacy has an order page, `web`: one small nginx web server. Tonight it moves into the hospital's own image registry. The hospital runs two registries, on your computer only:

- `registry`, at `localhost:5001`: open to anyone on this computer;
- `locked`, at `localhost:5002`: staff only. It has one staff account, and nobody knows its password, on purpose.

Start the two registries first. The first time, Docker also downloads the `registry:3` image:

```bash
docker compose up -d registry locked
```

Then start everything:

```bash
docker compose up -d
```

You'll see this:

```
[+] up 1/1
 ✘ Image ngnix:1.30-alpine Error pull access denied for ngnix, repository does not exist or...  1.3s
Error response from daemon: pull access denied for ngnix, repository does not exist or may require '
docker login'
```

Does the image need a password? Find out what's really wrong, without logging in to anything.

**Safe by design.** Both registries listen only on `127.0.0.1`, and keep their images in memory: `docker compose down` deletes everything in them. Nothing in this lab logs in anywhere, or pushes to Docker Hub. Please don't either: every mission works without it.

## How to read a pull or push error

| Signal | The command | What it tells you |
|---|---|---|
| **The full address** | Read the error | Docker fills in what you left out: `docker.io` for the registry, `library` for the owner, `latest` for the tag |
| **What a registry has, without pulling** | `docker buildx imagetools inspect IMAGE` | The image's details, straight from its registry. Nothing is downloaded |
| **Which computers an image was built for** | `docker buildx imagetools inspect IMAGE \| grep Platform` | One line for each build. `unknown/unknown` is information about a build, not a computer |
| **What the hospital registry holds** | `curl localhost:5001/v2/_catalog` | Every repository in it |
| **What Compose really gets from the registry** | `docker compose pull web` | Pulls `web`'s image from its registry, even when you already have a copy |

`docker tag SOURCE TARGET` gives an image a second name. `docker push` sends an image to the registry named at the start of its name.

## Your mission

1. **Read the error.** Is the image private? Prove what's really wrong, without logging in. Then fix `compose.yaml`, so that `curl localhost:8012` prints `Night pharmacy: open. Orders welcome.`
2. **A different error.** Pull `nginx:1.30-alpne`, with a wrong tag. Which part of the address does each error blame?
3. **Move into the hospital registry.** Make `web` use `localhost:5001/pharmacy/web:1.0`. It must really come from the registry: `curl localhost:5001/v2/_catalog` must list `pharmacy/web`, and `docker compose pull web` must say `Pulled`.
4. **The wrong computer.** Why does `docker pull --platform linux/arm64 mysql:5.7` fail? Find out which computers `mysql:5.7` was built for, without downloading it. Which MySQL version would work on an ARM computer?
5. **Bonus 1: every computer.** Which computer types does the image in your registry have? Make it have both `linux/amd64` and `linux/arm64`, without pulling anything.
6. **Bonus 2: the locked registry.** Push the page to the locked registry, as `localhost:5002/pharmacy/web:1.0`. Read the error: what's missing? Don't try to guess the password: nobody knows it.
7. **Bonus 3: Docker Hub's limit.** How many pulls can you make without a login, and how many do you have left? Use the two commands from Docker's docs (Hint 6).

## The chart to fill in

| The error says | What's wrong, or what's missing | Your fix |
|---|---|---|
| `pull access denied for ngnix` | | |
| `docker.io/library/nginx:1.30-alpne: not found` | | |
| `tag does not exist` (from `docker push`) | | |
| `not found` (from `docker compose pull web`, while the page works) | | |
| `no matching manifest for linux/arm64` | | |
| `no basic auth credentials` | | |

## Tools you'll need

```bash
docker buildx imagetools inspect nginx:1.30-alpine | grep Platform
docker buildx imagetools inspect mysql:5.7 | grep Platform
docker compose pull web
curl localhost:5001/v2/_catalog
curl localhost:8012
docker image ls localhost:5001/pharmacy/web
```

After you change `compose.yaml`, run `docker compose up -d` again. If a push to `localhost:5001` ever says `server gave HTTP response to HTTPS client`, read "Plain HTTP only on localhost" in [SOLUTION.md](SOLUTION.md).

## Hints (open one at a time)

<details>
<summary>Hint 1</summary>

Read the name in the error letter by letter. Then ask Docker Hub about the name in `compose.yaml` without pulling it: `docker buildx imagetools inspect`, then that name. Then ask about the name you meant.
</details>

<details>
<summary>Hint 2</summary>

On Docker Hub, a name that doesn't exist gets the same answer as a private one: `authorization failed`. So Docker says both: "repository does not exist or may require 'docker login'". A real name with a wrong tag gets a different answer: `not found`.
</details>

<details>
<summary>Hint 3</summary>

`docker push` doesn't take a destination. It sends an image you already have, to the registry at the start of the image's name. So give the image the right name first, with `docker tag`. Then watch out: Compose pulls only images you don't have yet, so your own copy can hide an empty registry. Ask the registry itself.
</details>

<details>
<summary>Hint 4</summary>

One image name can hold a list of builds, one for each computer type. `docker buildx imagetools inspect IMAGE | grep Platform` reads the list from the registry. `linux/amd64` is for Intel and AMD chips, and `linux/arm64` is for ARM chips, like Apple silicon. Try a newer MySQL version, like `mysql:8.4`.
</details>

<details>
<summary>Hint 5</summary>

If your push printed an `Info` line, read it. Then ask your registry: `docker buildx imagetools inspect localhost:5001/pharmacy/web:1.0`. `docker buildx imagetools create` copies an image from one registry to another, and each `-p` picks a computer type to copy. The original is `nginx:1.30-alpine` on Docker Hub.
</details>

<details>
<summary>Hint 6</summary>

For Bonus 2: the error's last words say what Docker didn't have. At work, you'd log in to that registry first. Not here: nobody knows the password. For Bonus 3, Docker's docs ("Docker Hub pull usage and limits") give two commands. You need `curl` and `jq`:

```bash
TOKEN=$(curl -s "https://auth.docker.io/token?service=registry.docker.io&scope=repository:ratelimitpreview/test:pull" | jq -r .token)
curl -s --head -H "Authorization: Bearer $TOKEN" https://registry-1.docker.io/v2/ratelimitpreview/test/manifests/latest | grep -i '^ratelimit'
```

`--head` asks only for the headers, and Docker's docs say that doesn't count as a pull. The `grep` keeps only the `ratelimit` lines. The full answer also includes your IP address, so don't paste it anywhere.
</details>

## Clean up

```bash
docker compose down
```

This removes the three containers, both registries with everything in them, and the network. Then remove the names you gave the image: `docker image rm localhost:5001/pharmacy/web:1.0`, and `docker image rm localhost:5002/pharmacy/web:1.0` if you did Bonus 2. The `registry:3` and `nginx:1.30-alpine` images stay. If nothing else uses them, remove them too: `docker image rm registry:3 nginx:1.30-alpine`.

The answers are in [SOLUTION.md](SOLUTION.md). Try first!
