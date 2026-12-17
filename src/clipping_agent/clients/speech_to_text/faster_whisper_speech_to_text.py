import threading

from faster_whisper import WhisperModel

from clipping_agent.clients.speech_to_text.base import SpeechToText
from clipping_agent.clients.speech_to_text.schemas import AudioSource, Segment, Transcript, Word
from clipping_agent.clients.speech_to_text.exceptions import SpeechToTextError


class FasterWhisperSpeechToText(SpeechToText):
    """Runs Whisper locally through faster-whisper (CTranslate2).

    The model is loaded on the first transcribe() call, not here, so creating this
    object is cheap. Once loaded it stays in memory for the life of the process.
    """

    def __init__(self, model_name: str, device: str, compute_type: str) -> None:
        self._model_name = model_name
        self._device = device
        self._compute_type = compute_type
        self._model: WhisperModel | None = None
        self._load_lock = threading.Lock()

    @property
    def model_name(self) -> str:
        return f"faster-whisper/{self._model_name}"

    def _get_model(self) -> WhisperModel:
        if self._model is None:
            with self._load_lock:
                if self._model is None:  # another thread may have loaded it while we waited
                    self._model = WhisperModel(
                        self._model_name, device=self._device, compute_type=self._compute_type
                    )
        return self._model

    def transcribe(self, audio: AudioSource, language: str | None = None) -> Transcript:
        try:
            model = self._get_model()
        except Exception as e:
            raise SpeechToTextError(
                f"Could not load model '{self._model_name}' on device '{self._device}': {e}"
            ) from e

        # faster-whisper decodes lazily: errors can come from transcribe() or while reading segments.
        try:
            return self._transcribe(model, audio, language)
        except Exception as e:
            raise SpeechToTextError(f"Transcription failed: {type(e).__name__}: {e}") from e

    @staticmethod
    def _transcribe(model: WhisperModel, audio: AudioSource, language: str | None) -> Transcript:
        segments, info = model.transcribe(audio, language=language, word_timestamps=True)
        return Transcript(
            language=info.language,
            language_probability=info.language_probability,
            duration=info.duration,
            segments=[
                Segment(
                    start=segment.start,
                    end=segment.end,
                    text=segment.text.strip(),
                    words=[
                        Word(
                            start=word.start,
                            end=word.end,
                            text=word.word.strip(),
                            probability=word.probability,
                        )
                        for word in segment.words or []
                    ],
                )
                for segment in segments
            ],
        )
