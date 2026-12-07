src/clipping_agent/
├── main.py              # creates app, include_router(...)
├── config.py            # global settings
├── schemas.py        # AppModel (shared Pydantic base)
├── exceptions.py        # global exceptions
│
├── videos/
│   ├── __init__.py
│   ├── router.py        # POST /videos/upload
│   ├── schemas.py       # VideoOut
│   ├── service.py       # upload/validation business logic
│   ├── constants.py     # ALLOWED_TYPES, MAX_SIZE
│   ├── config.py        # configs made via envs
│   ├── repository.py    # DB queries
│   └── exceptions.py    # UnsupportedVideoType
│
├── clips/
│   ├── router.py
│   ├── service.py
│   └── flows.py         # the multi-step clipping pipeline (Dispatch-style)
│
├── clients/                  # LAYER 3b: outside world (adapters)
│   ├── downloader.py         # Downloader protocol + YtDlpDownloader
│   ├── transcriber.py        # Transcriber protocol + WhisperTranscriber
│   ├── highlighter.py        # Highlighter protocol + LLMHighlighter
│   ├── video_cutter.py       # VideoCutter protocol + FfmpegCutter
│   └── storage.py            # Storage protocol + LocalStorage / S3Storage
