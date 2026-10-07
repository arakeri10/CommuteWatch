from fastapi import FastAPI

from app.config import Config

app = FastAPI()
config = Config()


@app.get("/")
def root():
    return config.get_information()


@app.get("/health")
def health():
    return {"status": "healthy"}


@app.get("/info")
def info():
    return config.get_information()
