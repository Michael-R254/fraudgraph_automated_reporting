# Stage 1: setting up the repository

## What we built

A workbench for the project. One command starts two databases, and another runs 20 tests. GitHub repeats the checks after every push.

## How it works

- **Docker Compose** reads `docker-compose.yml` and starts Neo4j (for the claims graph) and Postgres (for evidence packs and the audit log).
- **uv** installs the exact Python packages listed in `uv.lock`.
- **`config/settings.yaml`** holds numbers that affect results, such as the random seed. `settings.py` refuses bad values.
- **pytest** runs the tests. **Ruff** checks code style.
- **GitHub Actions** runs the same checks on a clean Linux computer, with placeholder passwords.

## Words to know

| Word | Meaning here |
| --- | --- |
| Image | The fixed recipe for a program, such as `postgres:18.7` |
| Container | A running copy of an image |
| Volume | Storage that outlives the container. Our database contents are here |
| Lock file | A list of exact package versions |
| Random seed | A starting number that makes "random" choices repeat exactly |

## Choices we made

| Choice | Why | Cost |
| --- | --- | --- |
| Two databases | The graph can be rebuilt from the files. The audit log cannot, so it is kept apart | Two things to run |
| Exact versions | The same code gives the same result later | Updates are done by hand |
| Databases open to this computer only | Nobody else on the network can reach them | Other computers cannot use them |
| Data and passwords ignored by Git | The repository is public | Each user downloads the data themselves |

## Limits

- The tests prove the setup works. They say nothing about finding fraud.
- `.env` is an ordinary text file. Anyone using this computer account can read it.
- Passwords are set the first time a database starts. Editing `.env` later does not change them.

## Likely interview questions

**What is the difference between an image, a container and a volume?**
An image is the recipe, a container is a running copy, and a volume is the storage that survives when the container is deleted. The volume is the one to back up.

**Why pin exact versions?**
So the project behaves the same on another computer or in six months. Without pinning, a package update could change a result and nobody would know why.

**What does a passing GitHub check prove?**
That the project installs and its tests pass on a clean computer, not only on mine. It does not prove that the tests cover everything, or that the fraud signals work.
