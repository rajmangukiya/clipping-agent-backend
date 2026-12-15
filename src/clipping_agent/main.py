from fastapi import FastAPI

from clipping_agent.clips.router import router as clips_router
from clipping_agent.config import get_settings
from clipping_agent.error_handlers import ERROR_RESPONSES, register_error_handlers
from clipping_agent.schemas import SuccessResponse
from clipping_agent.transcripts.router import router as transcripts_router
from clipping_agent.videos.router import router as videos_router

app = FastAPI(title=get_settings().app_name, responses=ERROR_RESPONSES)
register_error_handlers(app)

app.include_router(videos_router)
app.include_router(transcripts_router)
app.include_router(clips_router)


@app.get("/health")
def health() -> SuccessResponse[dict[str, str]]:
    return SuccessResponse(data={"service": "ok"})
