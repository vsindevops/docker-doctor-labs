# Lab 12 — Solution

Measured on Docker Desktop for Mac (Docker Desktop 4.100.0, Docker Engine 29.9.3, Compose 5.7.1, buildx 0.38.1, Apple Silicon).

In the terminal blocks below, `$` marks a command, and `⋮` marks output left out. Your digests, layer IDs and times will be different. On an Intel or AMD computer, a few answers change, and each one says so.

## What a pull or push error really means

| You see | It really means |
|---|---|
| `pull access denied for …, repository does not exist or may require 'docker login'` | On Docker Hub: the name is wrong, or the image is private and you aren't logged in. Docker Hub gives both the same answer, so check the name first |
| `failed to resolve reference "…": … not found` | The registry has no image by that name and tag. On Docker Hub, it's almost always the tag. Older Docker versions say `manifest unknown` |
| `tag does not exist` (from `docker push`) | No image on your computer has that name. Give it one first, with `docker tag` |
| `no matching manifest for linux/arm64/v8 in the manifest list entries` | The image has no build for your computer type |
| `no basic auth credentials` | The registry wants a login, and Docker has none for it |
| `denied: requested access to the resource is denied` (pushing to Docker Hub, not run here) | Usually, the name's owner isn't you: a name with no owner means `library`, the official images. Use your own Docker ID, and sign in first |
| `You have reached your pull rate limit` (Docker Hub, not run here) | Docker Hub's pull limit. Without a login, it counts per IP address |

## The chart

| The error says | What's wrong, or what's missing | The fix |
|---|---|---|
| `pull access denied for ngnix` | The name: `ngnix` | `nginx` |
| `docker.io/library/nginx:1.30-alpne: not found` | The tag: `1.30-alpne` | `1.30-alpine` |
| `tag does not exist` (from `docker push`) | No image has that name yet | `docker tag nginx:1.30-alpine localhost:5001/pharmacy/web:1.0` |
| `not found` (from `docker compose pull web`, while the page works) | The registry is empty. The page runs from your own copy | `docker push localhost:5001/pharmacy/web:1.0` |
| `no matching manifest for linux/arm64` | No build for that computer type | A version with your type, like `mysql:8.4`. Or `--platform linux/amd64`, emulated |
| `no basic auth credentials` | A login | At work: log in first. Here: nobody can |

## Start

The first time, the registries' command also downloads `registry:3`:

```
$ docker compose up -d registry locked
[+] up 11/11
 ✔ Image registry:3              Pulled                                                        19.7s
 ✔ Network pharmacy_default      Created                                                        0.0s
 ✔ Container pharmacy-registry-1 Started                                                        0.2s
 ✔ Container pharmacy-locked-1   Started                                                        0.2s
```

Then everything:

```
$ docker compose up -d
[+] up 1/1
 ✘ Image ngnix:1.30-alpine Error pull access denied for ngnix, repository does not exist or...  1.3s
Error response from daemon: pull access denied for ngnix, repository does not exist or may require '
docker login'
```

Compose can't get `web`'s image, so `web` never starts.

## Mission 1: read the error

An image name is an address. Docker's docs (`docker image tag`) give its parts:

```
[HOST[:PORT]/]NAMESPACE/REPOSITORY[:TAG]
```

Leave out the host, and Docker uses Docker Hub, `docker.io`. Leave out the namespace (the owner), and it uses `library`, "the namespace reserved for Docker Official Images". Leave out the tag, and it uses `latest`. So `ngnix:1.30-alpine` means `docker.io/library/ngnix:1.30-alpine`.

Read the name letter by letter: `ngnix`, not `nginx`. Ask Docker Hub about it, without pulling:

```
$ docker buildx imagetools inspect ngnix:1.30-alpine
ERROR: pull access denied, repository does not exist or may require authorization: server message: i
nsufficient_scope: authorization failed
```

`authorization failed`, for a name that doesn't exist. Docker Hub gives that answer both for a name that doesn't exist and for a private image you can't see. Docker can't tell which, so its message says both. Docker Engine's code (`daemon/containerd/image_pull.go`) turns that kind of failure into "pull access denied for %s, repository does not exist or may require 'docker login'". It makes one exception, `no basic auth credentials`, which you'll meet in Bonus 2. A login wouldn't help here: there's nothing to log in to.

The fix is one letter. The `web` service in `compose.yaml`:

```yaml
⋮
  web:                             # the pharmacy's order page
    image: nginx:1.30-alpine
    ports:
      - "127.0.0.1:8012:80"
    volumes:
      - ./web:/usr/share/nginx/html:ro
```

```
$ docker compose up -d
[+] up 14/14
 ✔ Image nginx:1.30-alpine       Pulled                                                        11.2s
 ✔ Container pharmacy-registry-1 Running                                                        0.0s
 ✔ Container pharmacy-locked-1   Running                                                        0.0s
 ✔ Container pharmacy-web-1      Started                                                        0.2s
$ curl localhost:8012
Night pharmacy: open. Orders welcome.
```

## Mission 2: a different error

The right name, with a wrong tag:

```
$ docker pull nginx:1.30-alpne
Error response from daemon: failed to resolve reference "docker.io/library/nginx:1.30-alpne": docker
.io/library/nginx:1.30-alpne: not found
```

A different error: `not found`. And Docker prints the full address it tried: `docker.io/library/nginx:1.30-alpne`. On Docker Hub, `access denied` points at the name (or your login), and `not found` points at the tag.

Older Docker versions (the older image store, before the containerd image store became the default in Docker Engine 29) say it another way: `manifest for … not found: manifest unknown`. Same meaning: that tag doesn't exist. On your own registry, a missing name says `not found` too: you'll see it in Mission 3.

## Mission 3: move into the hospital registry

Push the page to the hospital registry:

```
$ docker push localhost:5001/pharmacy/web:1.0
The push refers to repository [localhost:5001/pharmacy/web]
tag does not exist: localhost:5001/pharmacy/web:1.0
```

`docker push` takes no destination. It sends an image you already have, to the registry named at the start of the image's name. Docker's docs (`docker image tag`): "To push an image to a private registry and not the public Docker registry you must include the registry hostname and port (if needed)." So give the image that name first. `docker tag` adds a second name to the same image:

```
$ docker tag nginx:1.30-alpine localhost:5001/pharmacy/web:1.0
```

Then use that name in `compose.yaml`:

```yaml
⋮
  web:                             # the pharmacy's order page
    image: localhost:5001/pharmacy/web:1.0
    ports:
      - "127.0.0.1:8012:80"
    volumes:
      - ./web:/usr/share/nginx/html:ro
```

```
$ docker compose up -d
[+] up 3/3
 ✔ Container pharmacy-registry-1 Running                                                        0.0s
 ✔ Container pharmacy-locked-1   Running                                                        0.0s
 ✔ Container pharmacy-web-1      Started                                                        0.2s
$ curl localhost:8012
Night pharmacy: open. Orders welcome.
```

It works. But did the image come from the registry?

```
$ docker compose pull web
[+] pull 1/1
 ✘ Image localhost:5001/pharmacy/web:1.0 Error failed to resolve reference "localhost:5001/...  0.7s
Error response from daemon: failed to resolve reference "localhost:5001/pharmacy/web:1.0": localhost
:5001/pharmacy/web:1.0: not found
Error response from daemon: failed to resolve reference "localhost:5001/pharmacy/web:1.0": localhost
:5001/pharmacy/web:1.0: not found
$ curl localhost:5001/v2/_catalog
{"repositories":[]}
```

No. The registry is empty. Compose found `localhost:5001/pharmacy/web:1.0` on your computer, so it never asked the registry. The Compose Specification (`pull_policy`): "`missing`: Compose pulls the image only if it's not available in the platform cache." And: "This is the default option if you are not also using the Compose Build Specification." A server, or a CI job, has no such copy. It would fail exactly like `docker compose pull web` did.

Now push for real:

```
$ docker push localhost:5001/pharmacy/web:1.0
The push refers to repository [localhost:5001/pharmacy/web]
5d9331617dc5: Pushed
b90627b8f429: Pushed
18d3ad9bbc5d: Pushed
bcebba4e813d: Pushed
1535ce22ad1d: Pushed
704053a9fb4f: Pushed
a8748e061174: Pushed
733e3d14007f: Pushed
1.0: digest: sha256:5cb308c346c6d2bea51b7d4b71c2a60833d97925e5460a9eb18d656016aa9559 size: 2495

i Info → Not all multiplatform-content is present and only the available single-platform image was p
ushed
         sha256:83cc137be6094da4a311e2882a048eb15d463ff06250f4c05dd611d27468bdce -> sha256:5cb308c34
6c6d2bea51b7d4b71c2a60833d97925e5460a9eb18d656016aa9559
```

One `Pushed` line for each of the image's eight layers. Then read the `Info` line: only one build of the image went up. More about it in Bonus 1. (If your Docker uses the classic image store, Docker's older one, there was only ever one build on your computer: Docker's docs say that store "doesn't support image indices or manifest lists".) Now the registry has it:

```
$ docker compose pull web
[+] pull 1/1
 ✔ Image localhost:5001/pharmacy/web:1.0 Pulled                                                 0.7s
$ curl localhost:5001/v2/_catalog
{"repositories":["pharmacy/web"]}
```

## Mission 4: the wrong computer

```
$ docker pull --platform linux/arm64 mysql:5.7
Error response from daemon: no matching manifest for linux/arm64 in the manifest list entries: no ma
tch for platform in manifest: not found
```

On an ARM computer (Apple silicon, for example), a plain `docker pull mysql:5.7` fails the same way, as `linux/arm64/v8`, like in the video. On an Intel or AMD computer, the plain pull works, and downloads MySQL. That's why the mission asks for ARM on purpose. A failed pull leaves no image behind.

Read the image's list of builds from the registry, without pulling:

```
$ docker buildx imagetools inspect mysql:5.7
Name:      docker.io/library/mysql:5.7
MediaType: application/vnd.oci.image.index.v1+json
Digest:    sha256:4bc6bc963e6d8443453676cae56536f4b8156d78bae03c0145cbe47c2aad73bb

Manifests:
  Name:        docker.io/library/mysql:5.7@sha256:dab0a802b44617303694fb17d166501de279c3031ddeb28c56
ecf7fcab5ef0da
  MediaType:   application/vnd.oci.image.manifest.v1+json
  Platform:    linux/amd64
  Annotations:
    org.opencontainers.image.revision: 0097ab8a1fde788a9a51357339fa5498855623e2
    org.opencontainers.image.source:   https://github.com/docker-library/mysql.git#0097ab8a1fde788a9
a51357339fa5498855623e2:5.7
    org.opencontainers.image.url:      https://hub.docker.com/_/mysql
    org.opencontainers.image.version:  5.7.44

  Name:        docker.io/library/mysql:5.7@sha256:b46f7aa9c680644d4233655e3ef5ab3aa1e96ca118000501ab
2f178f03589616
  MediaType:   application/vnd.oci.image.manifest.v1+json
  Platform:    unknown/unknown
  Annotations:
    vnd.docker.reference.digest: sha256:dab0a802b44617303694fb17d166501de279c3031ddeb28c56ecf7fcab5e
f0da
    vnd.docker.reference.type:   attestation-manifest
```

One real build: `linux/amd64`, version `5.7.44`. The second entry, `unknown/unknown`, is not a computer: its annotation says `attestation-manifest`. Docker's docs: "Build attestations describe how an image was built, and what it contains." BuildKit's docs: "To prevent container runtimes from accidentally pulling or running the image described in the manifest, the `platform` property of the attestation manifest will be set to `unknown/unknown`".

`grep Platform` keeps only the list:

```
$ docker buildx imagetools inspect mysql:5.7 | grep Platform
  Platform:    linux/amd64
  Platform:    unknown/unknown
$ docker buildx imagetools inspect mysql:8.4 | grep Platform
  Platform:    linux/amd64
  Platform:    unknown/unknown
  Platform:    linux/arm64/v8
  Platform:    unknown/unknown
```

`mysql:8.4` has both `linux/amd64` and `linux/arm64/v8`. Two fixes:

1. **Use a version built for your computer,** like `mysql:8.4`. Check the app supports it first: 5.7 to 8.4 is a big upgrade.
2. **Run the `amd64` build on purpose,** with `--platform linux/amd64`. Docker's docs (multi-platform builds): "Docker Desktop supports running and building multi-platform images under emulation by default." Emulation is slower than running a build made for your computer.

## Bonus 1: every computer

Ask the registry about the image you pushed:

```
$ docker buildx imagetools inspect localhost:5001/pharmacy/web:1.0
Name:      localhost:5001/pharmacy/web:1.0
MediaType: application/vnd.oci.image.manifest.v1+json
Digest:    sha256:5cb308c346c6d2bea51b7d4b71c2a60833d97925e5460a9eb18d656016aa9559
```

One manifest, and no list of builds under it. Which build is it? Its digest, `5cb308c3…`, is one entry from `nginx:1.30-alpine`'s list on Docker Hub:

```
$ docker buildx imagetools inspect --raw nginx:1.30-alpine | jq -r '.manifests[] | .digest + "  " + .platform.architecture'
sha256:e34b30a4e3653605a212b827a52133b54fb40b187547e5899ecd5f0cbe5f9e90  amd64
⋮
sha256:5cb308c346c6d2bea51b7d4b71c2a60833d97925e5460a9eb18d656016aa9559  arm64
⋮
```

It's the `arm64` build: the one that matches the computer this was measured on. (On an Intel or AMD computer, yours is the `amd64` one.) Your push sent only the build your computer had. That's what the `Info` line said: "Not all multiplatform-content is present and only the available single-platform image was pushed". A server with the other kind of chip would find no build for it.

The fix: copy the builds you need, from Docker Hub straight into your registry:

```
$ docker buildx imagetools create -p linux/amd64 -p linux/arm64 --tag localhost:5001/pharmacy/web:1.0 nginx:1.30-alpine
[+] Building 10.2s (1/1) FINISHED
 => [internal] pushing localhost:5001/pharmacy/web                                            10.2s
$ docker buildx imagetools inspect localhost:5001/pharmacy/web:1.0 | grep Platform
  Platform:    linux/amd64
  Platform:    unknown/unknown
  Platform:    linux/arm64/v8
  Platform:    unknown/unknown
```

Now the registry has `linux/amd64` and `linux/arm64/v8`. `docker buildx imagetools create` copies between registries: nothing is added to your computer's images. buildx's docs: `--platform` means "Filter specified platforms of target image".

## Bonus 2: the locked registry

```
$ docker tag nginx:1.30-alpine localhost:5002/pharmacy/web:1.0
$ docker push localhost:5002/pharmacy/web:1.0
The push refers to repository [localhost:5002/pharmacy/web]
18d3ad9bbc5d: Unavailable
b90627b8f429: Unavailable
bcebba4e813d: Unavailable
5d9331617dc5: Unavailable
push access denied, repository does not exist or may require authorization: authorization failed: no
 basic auth credentials
```

`push access denied`, and at the end: `no basic auth credentials`. The registry asked for a user name and password, and Docker had none for it. The `Unavailable` lines are layers that never started uploading. Pulling from it fails the same way:

```
$ docker pull localhost:5002/pharmacy/web:1.0
Error response from daemon: failed to resolve reference "localhost:5002/pharmacy/web:1.0": pull acce
ss denied, repository does not exist or may require authorization: authorization failed: no basic au
th credentials
```

At work, you'd log in to that registry first. Here, nobody can: `locked/htpasswd` holds the one staff account's password only as a bcrypt hash (the only format the registry accepts), and the password itself was never written down.

Docker Hub's own push error, `denied: requested access to the resource is denied`, isn't run in this lab. It usually means the name's owner isn't you. A name with no owner means `library`, which is reserved for Docker Official Images. Docker Hub's docs tag an image with "your Docker Hub namespace and the repository name", like `my-namespace/my-repo:v1.0`. And: "You must be signed in before pushing an image to Docker Hub."

## Bonus 3: Docker Hub's limit

The two commands from Docker's docs:

```
$ TOKEN=$(curl -s "https://auth.docker.io/token?service=registry.docker.io&scope=repository:ratelimitpreview/test:pull" | jq -r .token)
$ curl -s --head -H "Authorization: Bearer $TOKEN" https://registry-1.docker.io/v2/ratelimitpreview/test/manifests/latest | grep -i '^ratelimit'
ratelimit-limit: 100;w=3600
ratelimit-remaining: 100;w=3600
```

`ratelimit-limit` is how many pulls you can make, and `ratelimit-remaining` is how many are left. `--head` doesn't use one up. Docker's docs: "Using GET emulates a real pull and counts towards the limit. Using HEAD won't."

Docker Hub's docs give the limit without a login as "100 per IPv4 address or IPv6 /64 subnet", per 6 hours. On the day this was measured, the answer said `w=3600`: a window of 3600 seconds. Trust what your own check says. In CI, many jobs can share one address. Docker Hub's docs: "the platform may use the same IPv4 address or IPv6 /64 subnet to pull images for multiple users." The fixes: log in, so pulls count against your account, or keep copies of the images you use in your own registry, like the hospital did. The registry's docs (pull through cache): "you can simply pull them manually and push them to a simple, local, private registry."

## Plain HTTP only on localhost

The hospital registry speaks plain HTTP, not HTTPS. By default, Docker allows that only for local registries. Push to the same registry by another name, `host.docker.internal` (Docker Desktop's name for your computer):

```
$ docker tag nginx:1.30-alpine host.docker.internal:5001/pharmacy/web:1.0
$ docker push host.docker.internal:5001/pharmacy/web:1.0
The push refers to repository [host.docker.internal:5001/pharmacy/web]
bcebba4e813d: Unavailable
5d9331617dc5: Unavailable
b90627b8f429: Unavailable
18d3ad9bbc5d: Unavailable
failed to do request: Head "https://host.docker.internal:5001/v2/pharmacy/web/blobs/sha256:b90627b8f
4292fd3cb63f0f27f0b11c37f04ba88ef3b78d4948ea0ace18c85e9": http: server gave HTTP response to HTTPS c
lient
$ docker image rm host.docker.internal:5001/pharmacy/web:1.0
Untagged: host.docker.internal:5001/pharmacy/web:1.0
```

`server gave HTTP response to HTTPS client`: Docker tried HTTPS, because that name isn't local. Docker's docs (`dockerd`): "Local registries, whose IP address falls in the 127.0.0.0/8 range, are automatically marked as insecure as of Docker 1.3.2. It isn't recommended to rely on this, as it may change in the future." And it did change: from Docker Engine 29.10, if you list any `insecure-registries` yourself, Docker Engine "no longer automatically treats loopback addresses (`127.0.0.0/8` and `::1/128`) as insecure registries" (Engine 29 release notes). If you've set that list, add `localhost:5001` to it. For a real registry, use HTTPS with a trusted certificate.

## Clean up

```
$ docker compose down
[+] down 4/4
 ✔ Container pharmacy-registry-1 Removed                                                        0.2s
 ✔ Container pharmacy-locked-1   Removed                                                        0.1s
 ✔ Container pharmacy-web-1      Removed                                                        0.2s
 ✔ Network pharmacy_default      Removed                                                        0.1s
$ docker image rm localhost:5001/pharmacy/web:1.0 localhost:5002/pharmacy/web:1.0
Untagged: localhost:5001/pharmacy/web:1.0
Deleted: sha256:5cb308c346c6d2bea51b7d4b71c2a60833d97925e5460a9eb18d656016aa9559
Untagged: localhost:5002/pharmacy/web:1.0
```

`docker compose down` removed both registries, and everything in them. `Untagged` means a name is gone. `Deleted` means an image on your computer lost its last name: the copy `docker compose pull web` got from the registry, the one build your push sent. `nginx:1.30-alpine` still has that build, so nothing is lost. `registry:3` and `nginx:1.30-alpine` stay. If nothing else uses them: `docker image rm registry:3 nginx:1.30-alpine`.

## Where you'll meet it at work

1. **It works on your laptop, and fails in CI.** Your laptop has the image already, so nothing is pulled. CI starts empty. Pull exactly what CI pulls: `docker compose pull`.
2. **A typo, or a tag that was never pushed.** On Docker Hub, the name gives `access denied`, and the tag gives `not found`.
3. **A new server with a different chip.** An image built on an ARM laptop has no `amd64` build, or the other way round. Check with `docker buildx imagetools inspect IMAGE | grep Platform`.
4. **Your company's private registry.** A new machine, or a CI job, with no login for it: `no basic auth credentials`, or `pull access denied`.
5. **Docker Hub's pull limit in shared CI.** Many jobs, one IP address. Log in, or keep copies in your own registry.

## Next episode

Episode 13, the finale: one broken app, five problems at once.

## The interview answer

> "A pull fails in CI but works on your laptop. What could it be?"

First, my laptop may not pull at all: Compose uses a cached copy, so I run the exact pull CI runs (`docker compose pull`). Then I read the full address in the error: registry, owner, name and tag. On Docker Hub, `pull access denied` means a wrong name or a missing login, and `not found` means a wrong tag. `no matching manifest` means the image has no build for that computer type: I check with `docker buildx imagetools inspect`. `no basic auth credentials` means CI has no login for that registry. And `toomanyrequests` means the shared IP address ran out of anonymous pulls: log in, or keep copies in our own registry.
