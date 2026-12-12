from fastapi import FastAPI

app = FastAPI(title="NLP71 AI Reliance Study API")


@app.get("/health")
def health():
    return {"status": "ok"}