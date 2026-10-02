from fastapi import FastAPI

app = FastAPI()


@app.get("/")
def root():
    return {
        "name": "CommuteWatch",
        "version": "1.0.0"
    }


@app.get("/health")
def health():
    return {
        "status": "healthy"
    }

@app.get("/info")
def info():
    return {
        "name": "CommuteWatch",
        "version": "1.0.0"
    }
