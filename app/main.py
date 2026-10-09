from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

from app.config import Config
from app.prim_api import PRIMAPI

app = FastAPI()
config = Config()
api = PRIMAPI()
templates = Jinja2Templates(directory=Path(__file__).parent / "templates")


@app.get("/", response_class=HTMLResponse)
def root(request: Request):
    return templates.TemplateResponse(request, "index.html", config.get_information())


@app.get("/health")
def health():
    return {"status": "healthy"}


@app.get("/info")
def info():
    return config.get_information()

@app.get("/estimated-timetable")
def estimated_timetable():
    return api.get_estimated_timetable(config.get_ligne_reference("6"))
