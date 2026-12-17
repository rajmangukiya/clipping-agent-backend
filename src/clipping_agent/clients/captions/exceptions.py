class CaptionError(Exception):
    """Building captions failed: bad style setting, unusable video size, or the file could not be written.

    Plain Exception on purpose: clients know nothing about HTTP.
    """
