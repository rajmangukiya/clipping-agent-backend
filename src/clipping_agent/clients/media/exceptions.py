class MediaError(Exception):
    """Processing a media file failed."""


class InvalidMedia(MediaError):
    """The file is not a playable video (corrupt, wrong format, no video stream)."""
