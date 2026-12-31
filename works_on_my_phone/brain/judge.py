"""Is this the crash that the user complained about?"""

import json

from works_on_my_phone.brain.gemini import Gemini
from works_on_my_phone.crash.log import Crash, read_traces
from works_on_my_phone.crash.match import same_crash


class Judge:
    def __init__(self, gemini: Gemini, complaint: str):
        self.gemini, self.complaint = gemini, complaint
        self.reported = [record for record in read_traces(complaint) if record.places]

    def fits(self, crash: Crash) -> bool:
        """If the report holds the same crash record, we are sure. Otherwise we ask the AI."""
        if any(same_crash(crash, record, nearest=3) for record in self.reported):
            return True
        state = {"bug_report": self.complaint[:4000], "crash_record": crash.text[:1500]}
        question = (
            "Is the crash in crash_record the problem that the user describes in bug_report? "
            "If bug_report names an error, it must be the same error."
        )
        answer = self.gemini.decide(
            json.dumps(state, ensure_ascii=False), {"fits": {"type": "noul", "instructions": question}}
        )
        return answer["fits"] >= 0.5
