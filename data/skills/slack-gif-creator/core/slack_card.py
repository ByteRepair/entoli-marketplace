"""The data for slack-gif-creator's slack-check card, ui/slack-check.xml."""

from __future__ import annotations

import json
from pathlib import Path

from .validators import (
    FPS_RANGE,
    MAX_COLORS,
    MAX_SIZE_MB,
    fps_in_range,
    validate_gif,
)


def write_slack_card(
    gif_path: str | Path, card_path: str | Path, is_emoji: bool = True
) -> bool:
    """
    Write the GIF's Slack checks as JSON for the slack-check card.

    Args:
        gif_path: Path to GIF file
        card_path: Where to write the card's JSON
        is_emoji: True for emoji GIF, False for message GIF

    Returns:
        True if every check passes
    """
    _, info = validate_gif(gif_path, is_emoji, verbose=False)
    if "error" in info:
        raise ValueError(info["error"])

    low, high = FPS_RANGE
    fps = round(info["fps"]) if info["fps"] else 0
    checks = [
        _check(
            "Dimensions",
            f"{info['width']}x{info['height']}",
            info["dimensions_pass"],
            "Emoji should be square, 64 to 128 px"
            if is_emoji
            else "Keep the short side 320 to 640 px, at most 2:1",
        ),
        _check(
            "Size",
            f"{info['size_kb']:.1f} KB",
            info["size_mb"] <= MAX_SIZE_MB,
            f"Over {MAX_SIZE_MB:g} MB: use fewer frames or colors",
        ),
        _check(
            "Frame rate",
            f"{fps} fps",
            fps_in_range(info["frame_count"], info["duration_ms"]),
            f"Use {low} to {high} fps",
        ),
        _check(
            "Colors",
            "256+" if info["colors"] > 256 else str(info["colors"]),
            info["colors"] <= MAX_COLORS,
            f"Over {MAX_COLORS}: fewer colors make a smaller file",
        ),
    ]
    failing = sum(not check["passed"] for check in checks)
    card = {
        "verdict": f"{failing} of {len(checks)} checks need a look"
        if failing
        else "Ready for Slack",
        "file": Path(gif_path).name,
        "kind": "Emoji" if is_emoji else "Message GIF",
        "checks": checks,
    }
    Path(card_path).write_text(json.dumps(card, indent=2), encoding="utf-8")
    print(
        'Show with the show_card tool: skill "slack-gif-creator", '
        f'card "slack-check", file "{card_path}"'
    )
    return not failing


def _check(name: str, value: str, passed: bool, problem: str) -> dict:
    """One row of the card; the problem is only said when the check fails."""
    check = {"name": name, "value": value, "passed": passed}
    if not passed:
        check["problem"] = problem
    return check
