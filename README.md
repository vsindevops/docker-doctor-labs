# Docker Doctor Labs

Broken Docker projects from the **Docker Doctor** series on the [Systems and Signals](https://www.youtube.com/@systemsandsignals) YouTube channel.

Every lab is a small app that is broken in a way real apps break. Your job is to find out **why**, fix it, and make sure it can't happen again. Try it yourself first, then watch the episode.

## How to use a lab

```bash
git clone https://github.com/vsindevops/docker-doctor-labs.git
cd docker-doctor-labs/ep01-exits-immediately
```

1. Read the lab's `README.md`. It shows how to start the app and what goes wrong.
2. Find the cause with the 5 checks below. Open a hint only if you are stuck.
3. Fix it, and prove it works.
4. Read `SOLUTION.md`, or watch the episode, and compare.

## The Docker Doctor's 5 checks

Run them in this order, every time.

| # | Check | The question | First command |
|---|---|---|---|
| 0 | **IS DOCKER UP?** | Is the hospital open? | `docker version` |
| 1 | **STATUS** | Is the patient alive? | `docker ps -a` |
| 2 | **LOGS** | What is the patient saying? | `docker logs <name>` |
| 3 | **INSPECT** | What does the medical report say? | `docker inspect <name>` |
| 4 | **INSIDE** | Let's look inside. | `docker exec -it <name> sh` |
| 5 | **AROUND** | Is something around it making it sick? | ports, networks, volumes, memory, disk |

Then: **fix it, prove it, prevent it.**

## Labs

| Episode | Lab | The symptom |
|---|---|---|
| 1 | [ep01-exits-immediately](ep01-exits-immediately) | `docker run` prints an ID, but the app never opens, and `docker ps` is empty |
| 2 | [ep02-exit-codes](ep02-exit-codes) | Eight services start at once. Compose shows one error, but more than one is broken |
| 3 | [ep03-oomkilled](ep03-oomkilled) | Works on a laptop, dies on a server with the same limit. And a website that says `Up` while its pages fail |
| 4 | [ep04-port-problems](ep04-port-problems) | The containers are `Up`, the ports look right, and the browser says "This site can't be reached" |
| 5 | [ep05-network-dns](ep05-network-dns) | Two containers on one laptop can't find each other by name. And a switchboard where every call fails |
| 6 | [ep06-permission-denied](ep06-permission-denied) | One line, `USER app`, and the app can't read its own settings, save its uploads or write to its volume |
| 7 | [ep07-changes-dont-show](ep07-changes-dont-show) | You ship version 2, and the website keeps showing version 1. Then a rebuild updates only half of it |
| 8 | [ep08-build-fails](ep08-build-fails) | A build that fails three times in a row, and then builds green and still won't start |
| 9 | [ep09-restart-health](ep09-restart-health) | Compose waits for "healthy" and gets it upside down: a service stuck in a restart loop passes, and one that works is "unhealthy" |
| 10 | [ep10-stop-signals](ep10-stop-signals) | `docker stop` takes seconds, the exit code is 137, and the app never writes its last line. It wasn't out of memory |
| 11 | [ep11-disk-full](ep11-disk-full) | `No space left on device`, while the computer has plenty of free space. And deleting the big file frees nothing |
| 12 | [ep12-pull-push](ep12-pull-push) | `pull access denied`, and nothing is locked. Then the page runs, but the registry it should come from is empty |
| 13 | [ep13-the-incident](ep13-the-incident) | The finale: one pull request, five good ideas, and the app is down. Find all five faults, then write the post-mortem |

That's the whole series: one lab for each of the thirteen episodes.

## Stay safe

- Labs only use small images and the names shown in each README (like `patient` and `box`). Clean up with the commands at the end of each lab.
- Never practise on a computer or server you use for real work.

## License

MIT. See [LICENSE](LICENSE).
