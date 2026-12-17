from clipping_agent.clients.media.schemas import Crop


def centre_crop(width: int, height: int, output_width: int, output_height: int) -> Crop:
    """The largest centred region of a width x height frame with the output's shape."""
    target = output_width / output_height
    if width / height > target:  # too wide: trim the sides
        crop_width, crop_height = _even(height * target), _even(height)
    else:  # too tall: trim top and bottom
        crop_width, crop_height = _even(width), _even(width / target)
    return Crop(
        x=(width - crop_width) // 2,
        y=(height - crop_height) // 2,
        width=crop_width,
        height=crop_height,
        output_width=output_width,
        output_height=output_height,
    )


def _even(value: float) -> int:
    # x264 with yuv420p needs even dimensions
    return max(2, int(value) // 2 * 2)
