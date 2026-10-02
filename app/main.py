from fastapi import FastAPI
from app.config import Config

app = FastAPI()


@app.get("/")
def root():
    return Config.get_information()


@app.get("/health")
def health():
    return {"status": "healthy"}


@app.get("/info")
def info():
    return Config.get_information()
