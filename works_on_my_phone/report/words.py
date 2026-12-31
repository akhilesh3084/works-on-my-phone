"""Writes a path as steps that a person can follow."""

from works_on_my_phone.search.replay import Path


def plain_steps(path: Path) -> list[str]:
    """One line per step, starting with opening the app."""
    lines = ["Install the app fresh and open it"]
    sideways = False
    for action in path:
        if action.do == "turn":
            sideways = not sideways
            lines.append("Turn the phone sideways" if sideways else "Turn the phone back upright")
        else:
            lines.append(action.words())
    return lines
