"""Read one identical two-line UTF-8 bulletin from each of five stations."""

import json
import re
import stat
from pathlib import Path

STATIONS = ("ash", "bay", "elm", "fir", "oak")
LEAD_MINUTES = 17
BULLETIN = re.compile(
    r"(?P<event>[^\r\n·]+) · (?P<start>(?:[01][0-9]|2[0-3]):[0-5][0-9])"
    r"\r?\n(?P<location>[^\r\n·]+)(?:\r?\n)?"
)
UNCERTAIN = re.compile(
    r"\b(?:or|tba|tbd|tbc|unknown|pending|undecided|unspecified)\b", re.IGNORECASE
)


def _clear_label(value: str) -> bool:
    return (
        value.strip() == value
        and any(c.isalpha() for c in value)
        and all(c.isalnum() or c in " -.'’&#()" for c in value)
        and UNCERTAIN.search(value) is None
    )


def intake(root: str | Path) -> dict:
    """Accept byte-identical bulletins in the observed format. Times wrap at midnight."""
    hold = {"state": "hold"}
    root = Path(root)
    notices = []
    try:
        if root.is_symlink():
            return hold
        for station in STATIONS:
            folder = root / station
            if not stat.S_ISDIR(folder.lstat().st_mode):
                return hold
            paths = [p for p in folder.iterdir() if p.name.lower().endswith(".txt")]
            if len(paths) != 1 or not stat.S_ISREG(paths[0].lstat().st_mode):
                return hold
            notices.append(paths[0].read_bytes())
        if len(set(notices)) != 1:
            return hold
        match = BULLETIN.fullmatch(notices[0].decode("utf-8"))
    except (OSError, UnicodeDecodeError):
        return hold

    if not match or not all(_clear_label(match[k]) for k in ("event", "location")):
        return hold
    hour, minute = map(int, match["start"].split(":"))
    arrival = (60 * hour + minute - LEAD_MINUTES) % (24 * 60)
    return {
        "state": "ready",
        **match.groupdict(),
        "arrive_by": f"{arrival // 60:02d}:{arrival % 60:02d}",
        "count": len(notices),
    }


if __name__ == "__main__":
    print(json.dumps(intake(Path(__file__).parent), ensure_ascii=False, indent=2))
