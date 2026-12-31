"""Is this the crash that the user complained about?"""

import json

from works_on_my_phone.brain.gemini import Gemini
from works_on_my_phone.crash.log import Crash, read_trace
from works_on_my_phone.crash.match import same_crash


class Judge:
    def __init__(self, gemini: Gemini, complaint: str):
        self.gemini, self.complaint = gemini, complaint
        written = read_trace(complaint)
        self.reported = written if written and written.places else None

    def fits(self, crash: Crash) -> bool:
        """If the report holds a crash record, compare the two. Only without one we have to ask the AI."""
        if self.reported:
            return same_crash(crash, self.reported, nearest=3)
        state = {"bug_report": self.complaint[:3000], "crash_record": crash.text[:1500]}
        question = "Could the crash in crash_record be the problem that the user describes in bug_report?"
        answer = self.gemini.decide(
            json.dumps(state, ensure_ascii=False), {"fits": {"type": "noul", "instructions": question}}
        )
        return answer["fits"] >= 0.5
