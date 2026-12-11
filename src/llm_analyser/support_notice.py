"""Occasional, non-intrusive support hint for interactive terminal sessions.

Rules:
- The first run only records when the tool was first used; nothing is shown.
- Nothing is shown until 14 days after that first use.
- At most one hint every 180 days.
- Hints go to stderr and only when stdout and stderr are both terminals.
- Set LLM_ANALYSER_NO_SUPPORT_NOTICE=1 or answer "never" to opt out permanently.
"""

import json
import os
import sys
import time
from pathlib import Path

FIRST_RUN_DELAY_S = 14 * 24 * 60 * 60
REPEAT_INTERVAL_S = 180 * 24 * 60 * 60
OPT_OUT_ENV = "LLM_ANALYSER_NO_SUPPORT_NOTICE"

SUPPORT_TEXT = (
    "Enjoying llm-analyser? Support its development: "
    "https://ko-fi.com/ewancroft · https://github.com/sponsors/ewanc26 "
    "(run with --support to print these links again; set "
    f"{OPT_OUT_ENV}=1 to hide this hint)"
)


def default_state_path() -> Path:
    """Return the state file location, under ~/.llm-analyser/."""
    return Path.home() / ".llm-analyser" / "support-notice.json"


def load_state(path: Path) -> dict:
    """Load notice state; a missing or corrupt file yields an empty state."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def save_state(path: Path, state: dict) -> None:
    """Persist notice state, ignoring write failures (the hint is optional)."""
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(state), encoding="utf-8")
    except OSError:
        pass


def is_due(state: dict, now: float) -> bool:
    """Return True when a hint should be shown at time `now` (seconds)."""
    if state.get("opted_out"):
        return False
    first_seen = state.get("first_seen")
    if first_seen is None:
        return False
    if now - first_seen < FIRST_RUN_DELAY_S:
        return False
    last_shown = state.get("last_shown")
    if last_shown is not None and now - last_shown < REPEAT_INTERVAL_S:
        return False
    return True


def maybe_show_support_hint(
    *,
    stream=None,
    interactive: bool | None = None,
    state_path: Path | None = None,
    now: float | None = None,
) -> bool:
    """Show the hint if it is due. Returns True when it was printed."""
    if os.environ.get(OPT_OUT_ENV):
        return False
    if interactive is None:
        interactive = sys.stdout.isatty() and sys.stderr.isatty()
    if not interactive:
        return False

    stream = stream if stream is not None else sys.stderr
    path = state_path if state_path is not None else default_state_path()
    now = time.time() if now is None else now

    state = load_state(path)
    if "first_seen" not in state:
        state["first_seen"] = now
        save_state(path, state)
        return False
    if not is_due(state, now):
        return False

    print(SUPPORT_TEXT, file=stream)
    state["last_shown"] = now
    save_state(path, state)
    return True


def opt_out(state_path: Path | None = None) -> None:
    """Permanently hide the hint for this user."""
    path = state_path if state_path is not None else default_state_path()
    state = load_state(path)
    state["opted_out"] = True
    save_state(path, state)
