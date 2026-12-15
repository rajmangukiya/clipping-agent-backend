class MediaError(Exception):
    """Processing a media file failed: ffmpeg missing, unreadable input, encoding error, timeout.

    Plain Exception on purpose: clients know nothing about HTTP.
    """
