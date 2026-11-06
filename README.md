# CommuteWatch

Real-time delays and disruptions for the RER, Transilien, metro and tram lines of Paris and
Île-de-France, with a history that measures how reliable each line is over time.

CommuteWatch reads live data from [PRIM (Île-de-France Mobilités)](https://prim.iledefrance-mobilites.fr),
computes the delay of every train itself, stores what it observes in PostgreSQL and serves it
through a REST API. It is the support of a DevOps pipeline: automated tests, CI/CD to Docker Hub,
Docker Compose, Kubernetes with a Helm chart, and infrastructure as code with Vagrant and Ansible.

## Table of contents

- [Work performed](#work-performed)
- [Architecture](#architecture)
- [Installation](#installation)
- [Usage](#usage)
- [API](#api)
- [Testing](#testing)
- [CI/CD pipeline](#cicd-pipeline)
- [Infrastructure as code: Vagrant and Ansible](#infrastructure-as-code-vagrant-and-ansible)
- [Docker and Docker Compose](#docker-and-docker-compose)
- [Kubernetes](#kubernetes)
- [Helm](#helm)
- [Screenshots](#screenshots)
- [Links](#links)
- [Authors](#authors)

## Work performed

| Part of the subject   | Status | What was done                                                                                                                   |
|-----------------------|--------|---------------------------------------------------------------------------------------------------------------------------------|
| 1. Web application    | Done   | FastAPI application using live PRIM data, PostgreSQL storage, health check                                                      |
| Tests                 | Done   | 157 tests: unit, API, configuration, resilience and PostgreSQL integration (98 % coverage)                                      |
| 2. CI/CD              | Done   | GitHub Actions: lint and tests against a real PostgreSQL service, then the image is built and pushed to Docker Hub              |
| 3. Vagrant + Ansible  | Done   | Ubuntu 24.04 VM provisioned with Python, PostgreSQL, the app (systemd) and a health check                                       |
| 4. Docker image       | Done   | `Dockerfile` + `.dockerignore`, image [`arakeri10/commutewatch`](https://hub.docker.com/r/arakeri10/commutewatch) on Docker Hub |
| 5. Docker Compose     | Done   | App + PostgreSQL with health check and persistent volume                                                                        |
| 6. Kubernetes         | Done   | Minikube: deployments, services, persistent volume and claim, ConfigMap, Secret, probes                                         |
| 7. Istio (bonus)      | To do  |                                                                                                                                 |
| 8. Monitoring (bonus) | To do  |                                                                                                                                 |
| Helm (bonus)          | Done   | Chart deploying the app and PostgreSQL, configurable with `values.yaml`, secrets given at install time                          |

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

   | Variable            | Description                                 | Default        |
   |---------------------|---------------------------------------------|----------------|
   | `PRIM_API_KEY`      | PRIM API key                                | required       |
   | `POSTGRES_USER`     | Database user                               | `commutewatch` |
   | `POSTGRES_PASSWORD` | Database password (letters and digits only) | required       |
   | `POSTGRES_DB`       | Database name                               | `commutewatch` |
   | `POSTGRES_HOST`     | Database host                               | `localhost`    |
   | `POSTGRES_PORT`     | Database port                               | `5432`         |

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

| Endpoint                                  | Description                                                                     |
|-------------------------------------------|---------------------------------------------------------------------------------|
| `GET /`                                   | Home page                                                                       |
| `GET /docs`                               | Interactive API documentation (Swagger UI)                                      |
| `GET /health`                             | Application and database health (does not call PRIM)                            |
| `GET /info`                               | Application name and version                                                    |
| `GET /api/lines?mode=`                    | Known lines, optionally filtered by mode (`rer`, `transilien`, `tram`, `metro`) |
| `GET /api/lines/{id}`                     | One line, e.g. `/api/lines/A`                                                   |
| `GET /api/lines/{id}/stops`               | Stations of a line                                                              |
| `GET /api/lines/{id}/passes?stop=&limit=` | Next passes with the computed delay and a summary                               |
| `GET /api/lines/{id}/status`              | Disruptions and planned works                                                   |
| `GET /api/lines/{id}/history?days=&stop=` | Reliability over the last `days` days (1 to 90)                                 |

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

| Code  | Meaning                                                                    |
|-------|----------------------------------------------------------------------------|
| `404` | Unknown line, or unknown stop on this line                                 |
| `422` | Invalid parameter (e.g. `limit=0`, `days=100`)                             |
| `502` | PRIM is unreachable                                                        |
| `503` | `PRIM_API_KEY` is not set, or the database is down (`/health`, `/history`) |

## Testing

The tests are split into five levels. Only the integration tests need a real PostgreSQL
database: the other levels mock PRIM and the database.

| Level         | What is tested                                                                                         |
|---------------|--------------------------------------------------------------------------------------------------------|
| Unit          | Delay computation, PRIM data parsing (with recorded PRIM responses), station names, PRIM client errors |
| Configuration | Environment variables, missing or invalid passwords                                                    |
| API           | Every endpoint, status codes and validation (PRIM and the database are mocked)                         |
| Resilience    | Database down, PRIM down, missing API key                                                              |
| Integration   | Real PostgreSQL: storage without duplicates, reliability statistics                                    |

### Without a database

The unit, configuration, API and resilience tests need neither Docker nor PostgreSQL:

```bash
pytest -m "not integration"    # leaves out the PostgreSQL tests
```

This command also leaves the database untouched when the container is running.

### All the tests, with PostgreSQL

**Start the PostgreSQL container before running `pytest`.** Without a reachable database, the
integration tests are skipped instead of failing, so a forgotten container goes unnoticed.

1. Start the PostgreSQL container and wait until it is healthy:

   ```bash
   docker compose up -d --wait postgres
   ```

2. Create the test database (need to be executed only once). The integration tests **empty the tables**, so they run
   against a separate database, `commutewatch_test`, as the CI does:

   ```bash
   docker compose exec postgres createdb -U commutewatch commutewatch_test
   ```

3. Run all the tests with coverage. The tests read the `.env` file themselves; `POSTGRES_DB`,
   **on the same line**, points them to the test database instead of the one in `.env`:

   ```bash
   POSTGRES_DB=commutewatch_test pytest --cov
   ```

   The result must show `157 passed` and no `skipped`.

### Lint

```bash
ruff check .
```

## CI/CD pipeline

The [GitHub Actions workflow](.github/workflows/ci-cd.yml) has two jobs:

```mermaid
flowchart TD
    E["Push on any branch<br>Pull request to master"] --> T

    subgraph T ["test"]
        T1["PostgreSQL 18 service"] --> T2["ruff check ."] --> T3["pytest --cov"]
    end

    T -- "failed" --> X["Pull request blocked<br>nothing is published"]
    T -- "passed, and it is a push on<br>master or release tag vX.Y.Z" --> D

    subgraph D ["deliver"]
        D1["docker build"] --> D2["docker push"]
    end

    D --> H[("Docker Hub<br>arakeri10/commutewatch<br>latest, sha-..., X.Y.Z")]
```

- **`test`** runs on every push and on every pull request to `master`. A failing lint or test
  blocks the pull request (`master` only accepts changes through pull requests).
- **`deliver`** runs only when `test` passes, after a merge on `master` or a release tag. It pushes
  the image to [Docker Hub](https://hub.docker.com/r/arakeri10/commutewatch):

  | Event             | Image tags                        | Version shown by `/info` |
  |-------------------|-----------------------------------|--------------------------|
  | Merge on `master` | `latest`, `sha-<commit>`          | `latest`                 |
  | Release `vX.Y.Z`  | `X.Y.Z`, `latest`, `sha-<commit>` | `X.Y.Z`                  |

  The version is set once, by the git tag, and passed to the image build (`--build-arg APP_VERSION`).
  The Docker Hub credentials are GitHub secrets (`DOCKERHUB_USERNAME`, `DOCKERHUB_TOKEN`).

The pipeline does continuous delivery: each release is ready to run from Docker Hub. Deployment is
done by hand (`kubectl apply -f k8s/` or `helm upgrade`), because the Minikube cluster runs locally
and cannot be reached from GitHub-hosted runners.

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

## Docker and Docker Compose

The [Dockerfile](Dockerfile) builds a small image based on `python:3.12-slim`. It runs as an
unprivileged user, only `requirements.txt` and `app/` are sent to the build
([.dockerignore](.dockerignore)), and no secret is stored in the image.

Run the image published by the CD:

```bash
docker run -p 8000:8000 --env-file .env arakeri10/commutewatch:2.0.0
```

Or build it yourself; the version shown by `/info` is given at build time (`dev` by default):

```bash
docker build --build-arg APP_VERSION=2.0.0 -t commutewatch:2.0.0 .
```

The [docker-compose.yml](docker-compose.yml) starts the app on port `8000` and PostgreSQL 18 with
a health check and a persistent volume. The app starts only once PostgreSQL is healthy.

```bash
docker compose up -d --build
docker compose ps
docker compose down
```

## Kubernetes

The [k8s/](k8s/) manifests deploy the application and PostgreSQL on Minikube:

| File                       | Content                                                                                     |
|----------------------------|---------------------------------------------------------------------------------------------|
| `configmap.yaml`           | Database host, port, name and user                                                          |
| `postgres-pv.yaml`         | PV (1 GiB, `hostPath` `/data/postgres`, `Retain`) and its PVC                               |
| `postgres-deployment.yaml` | PostgreSQL 18, 1 replica, `Recreate` strategy, `pg_isready` readiness probe                 |
| `postgres-service.yaml`    | ClusterIP `postgres`                                                                        |
| `app-deployment.yaml`      | 2 replicas of `arakeri10/commutewatch:2.0.0`, init container, readiness and liveness probes |
| `app-service.yaml`         | NodePort `30080`                                                                            |

Design choices:

- Readiness on `/health` (checks the database), liveness on `/info` (does not): a database outage
  takes the pods out of the service without restarting them.
- The init container waits for PostgreSQL, because the application creates its tables at startup.
- `Recreate` for PostgreSQL: two pods never write to the same volume.
- Fixed image tag, published by the CD on each release.
- The secrets are not committed: they are created with `kubectl`.

```bash
minikube start --driver=docker
kubectl create secret generic commutewatch-secrets \
  --from-literal=POSTGRES_PASSWORD=<letters and digits> \
  --from-literal=PRIM_API_KEY=<your PRIM key>
kubectl apply -f k8s/
kubectl get pods,svc,pv,pvc
curl http://$(minikube ip):30080/info

kubectl delete -f k8s/                                      # clean up (data kept in /data/postgres until minikube delete)
```

## Helm

The [Helm chart](helm/commutewatch) deploys the same stack as the [k8s/](k8s) manifests (the app,
PostgreSQL with a persistent volume, a ConfigMap and a Secret) in one command. `k8s/` holds the
raw manifests, `helm/` the same deployment as a configurable chart: do not deploy both on the same
cluster, they use the same resource names and node port.

Prerequisites: a running cluster (`minikube start`), [kubectl](https://kubernetes.io/docs/tasks/tools/)
and [Helm](https://helm.sh/docs/intro/install/).

```bash
helm lint helm/commutewatch                     # check the chart
helm install cw helm/commutewatch --set secrets.primApiKey=YOUR_KEY --set secrets.postgresPassword=YOUR_PASSWORD
kubectl get pods                                # 2 commutewatch pods and 1 postgres pod, "Running"
minikube service commutewatch --url             # URL of the application
```

The secrets are given at install time and never committed; the installation fails if
`secrets.postgresPassword` is missing.

```bash
helm upgrade cw helm/commutewatch --reuse-values --set app.replicas=3   # update a value
helm history cw                                                        # revisions
helm rollback cw 1                                                     # back to revision 1
helm uninstall cw                                                      # delete everything
```

Main values ([values.yaml](helm/commutewatch/values.yaml)):

| Value                                | Default                      | Role                                                   |
|--------------------------------------|------------------------------|--------------------------------------------------------|
| `app.image.repository`               | `arakeri10/commutewatch`     | Docker image of the application                        |
| `app.image.tag`                      | `appVersion` of `Chart.yaml` | Image version (must exist on Docker Hub)               |
| `app.replicas`                       | `2`                          | Number of application pods                             |
| `app.nodePort`                       | `30080`                      | Port to reach the application from outside the cluster |
| `postgres.database`, `postgres.user` | `commutewatch`               | Database name and user                                 |
| `postgres.storage`                   | `1Gi`                        | Size of the database volume                            |
| `secrets.primApiKey`                 | empty                        | PRIM API key                                           |
| `secrets.postgresPassword`           | empty (required)             | Database password                                      |

The container port, the health check paths and the PostgreSQL service stay fixed: they must
match the application and each other. PostgreSQL always runs as a single pod, because several
pods would write to the same volume.

## Screenshots

### 1. Application

![Swagger UI](image/swaggerui.png)
![Health check](image/health.png)
![Next passes](image/passes.png)
![History](image/history.png)

### 2. Tests and CI/CD

![Tests and coverage](image/tests.png)
![CI run](image/CI.png)
![CI/CD run, details](image/CICD.png)

### 3. Vagrant and Ansible

![Vagrant provisioning](image/vagrant1.png)
![Vagrant provisioning, health checks](image/vagrant2.png)
![Inside the VM](image/vagrantssh.png)

### 4. Docker Compose

![docker compose ps](image/compose.png)

### 5. Docker Hub

![Docker Hub tags: latest and sha-1c84b2f share the same digest](image/dockerhub.png)

### 6. Kubernetes

![kubectl get pods,svc,pv,pvc](image/k8s-resources.png)
![Application on Minikube](image/k8s-info.png)

## Links

- GitHub repository: <https://github.com/arakeri10/DevopsWithSRE>
- Docker Hub: <https://hub.docker.com/r/arakeri10/commutewatch>
- PRIM, Île-de-France Mobilités: <https://prim.iledefrance-mobilites.fr>

## Authors

- Aurélie Jolivet ([@aureliejlvt](https://github.com/aureliejlvt))
- Raphaël Perroy ([@arakeri10](https://github.com/arakeri10))

ECE Ing4 CYB, group Gr01
