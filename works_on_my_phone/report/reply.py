"""Writes the answer as a GitHub comment.

Parts of it come from the app and from a stranger's report, so they are made harmless first:
nobody gets notified by an @name, no link or picture is loaded, and nothing can break out of a code block.
"""

import re

from works_on_my_phone.report.result import Result
from works_on_my_phone.report.words import plain_steps

PROJECT = "https://github.com/akhilesh3084/works-on-my-phone"
FOOTER = f"\n\n<sub>Answered by [Works On My Phone]({PROJECT}) on a virtual Android phone.</sub>"
LONGEST = 1500  # letters of the crash record


def write_reply(result: Result) -> str:
    return (_found(result) if result.found else _not_found(result)) + FOOTER


def _found(result: Result) -> str:
    steps = "\n".join(f"{number}. {_harmless(step)}" for number, step in enumerate(plain_steps(result.path), 1))
    record = result.crash.text[:LONGEST].replace("```", "'''")
    return (
        f"### I made it crash\n\n{steps}\n\n"
        f"**What happens:** the app crashes with `{result.crash.short}`. "
        f"It crashed in {result.repeats} of {result.tries} tries, each from a fresh install.\n\n"
        f"<details><summary>Crash record</summary>\n\n```\n{record}\n```\n</details>"
    )


def _not_found(result: Result) -> str:
    lines = [f"### I could not make it crash\n\nI tried {len(result.tried)} actions from this report."]
    if result.needs != "nothing":
        lines.append(
            f"This crash may need {'an account' if result.needs == 'login' else 'the internet'}. I have neither."
        )
    if result.other_crashes:
        lines.append("I did see other crashes: " + ", ".join(f"`{crash}`" for crash in result.other_crashes) + ".")
    if result.question:
        lines.append(f"**This would help:** {_harmless(result.question)}")
    return "\n\n".join(lines)


def _harmless(text: str) -> str:
    text = " ".join(text.split())[:300]
    text = re.sub(r"([\\`*_\[\]<>#|!~])", r"\\\1", text)
    return text.replace("@", "@\u200b").replace("://", ":\u200b//")
