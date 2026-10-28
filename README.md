# CommuteWatch

a dynamic map to know trend for metro, RER, train, bus and tram in Paris and around

## Functionality

1. 
2. 

## Installation

This application is written in Python with FastAPI.

1. [Install Python 3.12](https://www.python.org/downloads/)

3. Install application

Go to the root directory of the application (where `requirements.txt` file located) and run:

```
pip install -r requirements-dev.txt
```

## Usage

1. Configure the environment

Copy the template and fill in your PRIM API key (get one at https://prim.iledefrance-mobilites.fr):

```
cp .env.example .env
```

2. Start a web server

From the root directory of the project run:

```
python -m uvicorn app.main:app --env-file .env
```

It will start a web server available in your browser at http://localhost:8000.

## API

| Endpoint | Description |
|---|---|
| `GET /health` | Health check (does not call PRIM) |
| `GET /info` | Application name and version |
| `GET /api/lines?mode=` | Known lines, optionally filtered by mode (`rer`, `transilien`, `tram`, `metro`) |
| `GET /api/lines/{id}` | One line, e.g. `/api/lines/A` |
| `GET /api/lines/{id}/passes?stop=&limit=` | Upcoming passes with the computed delay and a summary |
| `GET /api/lines/{id}/status` | Disruptions and planned works published by PRIM |
| `GET /estimated-timetable?line=` | Raw PRIM response, for debugging |

A pass looks like:

```json
{
  "destination": "Boissy-Saint-Léger",
  "stop": "STIF:StopArea:SP:473109:",
  "platform": "2B",
  "scheduledTime": "2026-10-07T09:53:30.000Z",
  "expectedTime": "2026-10-07T09:59:04.000Z",
  "delayMinutes": 5,
  "status": "delayed"
}
```

`status` is computed from the delay (`on_time`, `delayed` from 1 minute, `early`, `cancelled`,
`unknown`), because PRIM often reports late trains as `ON_TIME`.

Errors: `404` unknown line, `502` PRIM unreachable, `503` `PRIM_API_KEY` not set.

## Testing

From the root directory of the project, run:

```
pytest
```
