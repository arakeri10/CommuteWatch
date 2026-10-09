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

## Testing

From the root directory of the project, run:

```
pytest
```
