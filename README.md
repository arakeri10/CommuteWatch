# CommuteWatch

Real-time delays and disruptions for the RER, Transilien, metro and tram lines of Paris and
Île-de-France, with a history that measures how reliable each line is over time.

CommuteWatch reads live data from [PRIM (Île-de-France Mobilités)](https://prim.iledefrance-mobilites.fr),
computes the delay of every train itself, stores what it observes in PostgreSQL and serves it
through a REST API. It is the support of a DevOps pipeline: automated tests, CI, Docker, Docker
Compose and infrastructure as code with Vagrant and Ansible.

## Table of contents

- [Work performed](#work-performed)
- [Architecture](#architecture)
- [Installation](#installation)
- [Usage](#usage)
- [API](#api)
- [Testing](#testing)
- [CI pipeline](#ci-pipeline)
- [Docker and Docker Compose](#docker-and-docker-compose)
- [Infrastructure as code: Vagrant and Ansible](#infrastructure-as-code-vagrant-and-ansible)
- [Screenshots](#screenshots)
- [Links](#links)
- [Authors](#authors)

## Work performed

| Part of the subject | Status | What was done |
|---|---|---|
| 1. Web application | Done | FastAPI application using live PRIM data, PostgreSQL storage, health check |
| Tests | Done | 160 tests: unit, API, configuration, resilience and PostgreSQL integration (98 % coverage) |
| 2. CI/CD | CI done, CD to do | GitHub Actions: lint (ruff), tests and coverage, against a real PostgreSQL service |
| 3. Vagrant + Ansible | Done | Ubuntu 24.04 VM provisioned with Python, PostgreSQL, the app (systemd) and a health check |
| 4. Docker image | Image done, Docker Hub push to do | `Dockerfile` + `.dockerignore`, image `arakeri10/commutewatch` |
| 5. Docker Compose | Done | App + PostgreSQL with health check and persistent volume |
| 6. Kubernetes | Done | |
| 7. Istio (bonus) | To do | |
| 8. Monitoring (bonus) | To do | |
| Helm (bonus) | To do | |

### Application features

- **45 lines**: RER A–E, Transilien H–V, trams T1–T14 and metro 1–14 (with 3bis and 7bis).
- **Next passes** of a line, optionally filtered by station (name, id or PRIM identifier).
- **Delay computation**: CommuteWatch compares scheduled and expected times itself, because PRIM
  often reports late trains as `ON_TIME`. Each pass gets a status (`on_time`, `delayed`, `early`,
  `cancelled`, `unknown`).
- **Station names**: PRIM only gives identifiers; they are turned into station names with the
  Île-de-France Mobilités open data ([app/data/stops.json](app/data/stops.json), rebuilt with
  `python -m scripts.build_stops`).
- **Disruptions**: incidents and planned works of a line.
- **History and reliability**: every pass and disruption is stored in PostgreSQL, without
  duplicates. `/history` gives the on-time rate, delays, cancellations and disruptions, overall and
  hour by hour.
- **Health check and resilience**: `/health` checks the database. The live endpoints keep working
  when the database is down; a PRIM outage returns `502`, a missing API key `503`.
- **Configuration**: everything comes from environment variables (`.env`, never committed).

## Architecture

```text
   Browser / curl
         |
         v
  +-------------------------+        +---------------------------+
  |  CommuteWatch           | -----> |  PRIM (Île-de-France      |
  |  Python 3.12 / FastAPI  |  HTTP  |  Mobilités) live data     |
  +-------------------------+        +---------------------------+
         |
         v
  PostgreSQL 18 (passes, disruptions)
```

## Installation

Prerequisites:

- [Python 3.12](https://www.python.org/downloads/)
- [Docker](https://docs.docker.com/get-docker/)
- [Vagrant](https://developer.hashicorp.com/vagrant/install) and
  [VirtualBox](https://www.virtualbox.org/wiki/Downloads) (for the VM only)
- A free PRIM API key: create an account on <https://prim.iledefrance-mobilites.fr>

1. Clone the repository:

   ```bash
   git clone https://github.com/arakeri10/DevopsWithSRE.git
   cd DevopsWithSRE
   ```

2. Create a virtual environment and install the dependencies:

   ```bash
   python -m venv .venv
   source .venv/bin/activate      # Windows: .venv\Scripts\activate
   pip install -r requirements-dev.txt
   ```

3. Copy the environment template, then fill in your PRIM API key and a PostgreSQL password:

   ```bash
   cp .env.example .env
   ```

   | Variable | Description | Default |
   |---|---|---|
   | `PRIM_API_KEY` | PRIM API key | required |
   | `APP_VERSION` | Version shown by `/info` | `1.0.0` |
   | `POSTGRES_USER` | Database user | `commutewatch` |
   | `POSTGRES_PASSWORD` | Database password (letters and digits only) | required |
   | `POSTGRES_DB` | Database name | `commutewatch` |
   | `POSTGRES_HOST` | Database host | `localhost` |
   | `POSTGRES_PORT` | Database port | `5432` |

   > If PostgreSQL is already installed on your machine, port `5432` is taken: set
   > `POSTGRES_PORT=5433` in `.env` and use `"5433:5432"` in `docker-compose.yml`.

## Usage

All commands are run from the root of the repository.

```bash
docker compose up -d postgres                        # start PostgreSQL
python -m uvicorn app.main:app --env-file .env       # start the application
```

Open <http://localhost:8000>, or <http://localhost:8000/docs> for the interactive API
documentation. Examples:

```bash
curl http://localhost:8000/health
curl "http://localhost:8000/api/lines/A/passes?limit=5"
curl "http://localhost:8000/api/lines/B/passes?stop=Chatelet%20les%20Halles&limit=5"
curl "http://localhost:8000/api/lines/A/history?days=7"
```

## API

| Endpoint | Description |
|---|---|
| `GET /` | Home page |
| `GET /docs` | Interactive API documentation (Swagger UI) |
| `GET /health` | Application and database health (does not call PRIM) |
| `GET /info` | Application name and version |
| `GET /api/lines?mode=` | Known lines, optionally filtered by mode (`rer`, `transilien`, `tram`, `metro`) |
| `GET /api/lines/{id}` | One line, e.g. `/api/lines/A` |
| `GET /api/lines/{id}/stops` | Stations of a line |
| `GET /api/lines/{id}/passes?stop=&limit=` | Next passes with the computed delay and a summary |
| `GET /api/lines/{id}/status` | Disruptions and planned works |
| `GET /api/lines/{id}/history?days=&stop=` | Reliability over the last `days` days (1 to 90) |

A pass returned by `/passes`:

```json
{
  "destination": "Boissy-Saint-Léger",
  "stop": "Maisons-Laffitte",
  "platform": "2B",
  "scheduledTime": "2026-10-07T09:53:30.000Z",
  "expectedTime": "2026-10-07T09:59:04.000Z",
  "delayMinutes": 5,
  "status": "delayed"
}
```

| Code | Meaning |
|---|---|
| `404` | Unknown line, or unknown stop on this line |
| `422` | Invalid parameter (e.g. `limit=0`, `days=100`) |
| `502` | PRIM is unreachable |
| `503` | `PRIM_API_KEY` is not set, or the database is down (`/health`, `/history`) |

## Testing

Start PostgreSQL first (`docker compose up -d postgres`). The tests read the `.env` file
themselves.

```bash
pytest --cov                   # all tests with coverage
pytest -m "not integration"    # without the PostgreSQL tests
ruff check .                   # lint
```

Without a reachable database, the integration tests are skipped instead of failing.
**Warning:** they empty the tables, so do not run them against a database you want to keep.

| Level | What is tested |
|---|---|
| Unit | Delay computation, PRIM data parsing (with recorded PRIM responses), station names, PRIM client errors |
| Configuration | Environment variables, missing or invalid passwords |
| API | Every endpoint, status codes and validation (PRIM and the database are mocked) |
| Resilience | Database down, PRIM down, missing API key |
| Integration | Real PostgreSQL: storage without duplicates, reliability statistics |

## CI pipeline

The [GitHub Actions workflow](.github/workflows/python-app.yml) runs on every push and pull
request to `master`: it starts a PostgreSQL 18 service, installs the dependencies, runs
`ruff check .` and then `pytest --cov`. A failing lint or test blocks the pull request.

## Docker and Docker Compose

The [Dockerfile](Dockerfile) builds a small image based on `python:3.12-slim`. It runs as an
unprivileged user, only `requirements.txt` and `app/` are sent to the build
([.dockerignore](.dockerignore)), and no secret is stored in the image.

```bash
docker build -t arakeri10/commutewatch:1.0.0 .
docker run -p 8000:8000 --env-file .env arakeri10/commutewatch:1.0.0
```

The [docker-compose.yml](docker-compose.yml) starts the app on port `8000` and PostgreSQL 18 with
a health check and a persistent volume. The app starts only once PostgreSQL is healthy.

```bash
docker compose up -d --build
docker compose ps
docker compose down        # add -v to also delete the database volume
```

## Infrastructure as code: Vagrant and Ansible

The [Vagrantfile](iac/Vagrantfile) creates an Ubuntu 24.04 VM (1 CPU, 1 GB RAM). The repository
is synced to `/opt/commutewatch` and port `8000` is forwarded to `localhost:8000`. Ansible runs
inside the VM (`ansible_local`), so it does not need to be installed on Windows.

The [playbook](iac/ansible/playbook.yml):

1. installs Python 3, venv and pip;
2. installs PostgreSQL and creates its user and database;
3. installs the application in a virtualenv and runs it as a systemd service that restarts on
   failure; secrets are written to `/etc/commutewatch.env`, readable by root only;
4. checks that `/health` answers `healthy` with the database `up`, and that the app reaches PRIM.

The PRIM key is read from the `PRIM_API_KEY` environment variable or from the `.env` file. Running
the playbook again changes nothing (`changed=0`): it is idempotent.

```bash
cd iac
vagrant up              # create and provision the VM
vagrant provision       # run the playbook again
vagrant ssh             # open a shell in the VM
vagrant destroy -f      # delete the VM
```

## Screenshots

### Application

![Swagger UI](image/swaggerui.png)
![Health check](image/health.png)
![Next passes](image/passes.png)
![History](image/history.png)

### Tests and CI

![Tests and coverage](image/tests.png)
![CI run](image/CI.png)
![CI run, details](image/CIrunbis.png)

### Docker Compose

![docker compose ps](image/compose.png)

### Vagrant and Ansible

![Vagrant provisioning](image/vagrant1.png)
![Vagrant provisioning, health checks](image/vagrant2.png)
![Inside the VM](image/vagrantssh.png)

## Links

- GitHub repository: <https://github.com/arakeri10/DevopsWithSRE>
- Docker Hub: <https://hub.docker.com/r/arakeri10/commutewatch>
- PRIM, Île-de-France Mobilités: <https://prim.iledefrance-mobilites.fr>

## Authors

- Aurélie Jolivet
- Raphaël Perroy
