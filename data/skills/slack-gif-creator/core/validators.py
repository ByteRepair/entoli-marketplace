#!/usr/bin/env python3
"""
Validators - Check if GIFs meet Slack's requirements.

These validators help ensure your GIFs meet Slack's size, dimension, frame
rate and color constraints.
"""

from __future__ import annotations

from pathlib import Path

MAX_SIZE_MB = 5.0
FPS_RANGE = (10, 30)
MAX_COLORS = 128


def gif_stats(gif_path: str | Path) -> dict:
    """Dimensions, size, frames, timing and color count, in one pass over the GIF."""
    from PIL import Image

    gif_path = Path(gif_path)
    size_bytes = gif_path.stat().st_size
    frames = duration_ms = colors = 0
    with Image.open(gif_path) as img:
        width, height = img.size
        while True:
            try:
                img.seek(frames)
            except EOFError:
                break
            frames += 1
            duration_ms += img.info.get("duration", 100)
            # Frames after the first decode as RGB composites, which can pass
            # 256 colors; getcolors then gives None.
            found = img.getcolors(maxcolors=257)
            colors = max(colors, len(found) if found else 257)
    return {
        "file": str(gif_path),
        "width": width,
        "height": height,
        "size_kb": size_bytes / 1024,
        "size_mb": size_bytes / 1024 / 1024,
        "frame_count": frames,
        "duration_ms": duration_ms,
        "duration_seconds": duration_ms / 1000 if duration_ms else None,
        "fps": frames * 1000 / duration_ms if duration_ms else None,
        "colors": colors,
    }


def fps_in_range(frames: int, duration_ms: int) -> bool:
    """Whether a GIF's average frame delay lands in [FPS_RANGE].

    GIF delays are stored in hundredths of a second, so 30 fps is written as
    30 ms frames and plays at 33 fps. The 5 ms allowance accepts that rounding
    at either end of the range.
    """
    if not frames or not duration_ms:
        return False
    low, high = FPS_RANGE
    avg_ms = duration_ms / frames
    return 1000.0 / high - 5.0 <= avg_ms <= 1000.0 / low + 5.0


def validate_gif(
    gif_path: str | Path, is_emoji: bool = True, verbose: bool = True
) -> tuple[bool, dict]:
    """
    Validate GIF for Slack (dimensions, size, frame rate, colors).

    Args:
        gif_path: Path to GIF file
        is_emoji: True for emoji (128x128 recommended), False for message GIF
        verbose: Print validation details

    Returns:
        Tuple of (passes: bool, results: dict with all details)
    """
    gif_path = Path(gif_path)

    if not gif_path.exists():
        return False, {"error": f"File not found: {gif_path}"}

    try:
        stats = gif_stats(gif_path)
    except Exception as e:
        return False, {"error": f"Failed to read GIF: {e}"}

    width, height = stats["width"], stats["height"]

    if is_emoji:
        optimal = width == height == 128
        acceptable = width == height and 64 <= width <= 128
        dim_pass = acceptable
    else:
        optimal = None
        aspect_ratio = (
            max(width, height) / min(width, height)
            if min(width, height) > 0
            else float("inf")
        )
        dim_pass = aspect_ratio <= 2.0 and 320 <= min(width, height) <= 640

    size_pass = stats["size_mb"] <= MAX_SIZE_MB
    fps_pass = fps_in_range(stats["frame_count"], stats["duration_ms"])
    colors_pass = stats["colors"] <= MAX_COLORS
    passes = dim_pass and size_pass and fps_pass and colors_pass

    results = {
        **stats,
        "passes": passes,
        "dimensions_pass": dim_pass,
        "size_pass": size_pass,
        "fps_pass": fps_pass,
        "colors_pass": colors_pass,
        "is_emoji": is_emoji,
        "optimal": optimal,
    }

    if verbose:
        fps = stats["fps"]
        total_duration = stats["duration_seconds"]
        print(f"\nValidating {gif_path.name}:")
        print(
            f"  Dimensions: {width}x{height}"
            + (
                f" ({'optimal' if optimal else 'acceptable'})"
                if is_emoji and dim_pass
                else ""
            )
        )
        print(
            f"  Size: {stats['size_kb']:.1f} KB"
            + (f" ({stats['size_mb']:.2f} MB)" if stats["size_mb"] >= 1.0 else "")
        )
        print(
            f"  Frames: {stats['frame_count']}"
            + (f" @ {fps:.1f} fps ({total_duration:.1f}s)" if fps else "")
        )
        print(f"  Colors: {stats['colors']}")

        if not dim_pass:
            print(
                f"  Note: {'Emoji should be 128x128' if is_emoji else 'Unusual dimensions for Slack'}"
            )
        if not size_pass:
            print(f"  Note: Over {MAX_SIZE_MB:g} MB - consider fewer frames/colors")
        if not fps_pass:
            low, high = FPS_RANGE
            print(f"  Note: Frame rate should be {low} to {high} fps")
        if not colors_pass:
            print(f"  Note: Over {MAX_COLORS} colors - fewer colors make a smaller file")

    return passes, results


def is_slack_ready(
    gif_path: str | Path, is_emoji: bool = True, verbose: bool = True
) -> bool:
    """
    Quick check if GIF is ready for Slack.

    Args:
        gif_path: Path to GIF file
        is_emoji: True for emoji GIF, False for message GIF
        verbose: Print feedback

    Returns:
        True if every Slack check passes
    """
    passes, _ = validate_gif(gif_path, is_emoji, verbose)
    return passes
