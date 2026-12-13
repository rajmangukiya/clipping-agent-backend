from fastapi import FastAPI

from clipping_agent.config import get_settings
from clipping_agent.transcripts.router import router as transcripts_router
from clipping_agent.videos.router import router as videos_router

app = FastAPI(title=get_settings().app_name)

app.include_router(videos_router)
app.include_router(transcripts_router)

@app.get("/health")
def health():
    return {"status": "ok"}