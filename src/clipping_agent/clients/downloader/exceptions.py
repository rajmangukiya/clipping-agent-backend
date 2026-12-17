class DownloadError(Exception):
    """Downloading a video failed on our side or the source's (network, server error)."""


class SourceRejected(DownloadError):
    """The link cannot be imported: unsupported site, private/removed video, live stream, too long."""
