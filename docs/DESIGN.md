# How it works, and why

## The problem
People report crashes without the steps that cause them. In a [study of 180 reports](https://arxiv.org/abs/2301.01235), most reports missed something. A developer cannot fix, and cannot prove they fixed, what they cannot repeat.

An AI can read the report. It cannot know a detail that nobody wrote down, such as "the phone was turned while the dialog was open". So this tool is a **search** that uses an AI as its sense of direction.

## The loop
1. **Plan.** One AI call turns the report into up to three ideas: a checklist of steps, and texts to type. If the bug seems to need a login or the internet, the answer says so. The tool still tries, because the AI can be wrong about this.
2. **Start clean.** The app's data and the phone's files are wiped, and the app is opened.
3. **Look.** Android describes the screen as a tree. We turn it into a list of possible actions.
4. **Choose.** One AI call answers: "is this step done?" and "which action fits next?". Every action gets a probability.
5. **Act,** then read the phone's log for a crash.
6. **Remember.** The options that were not taken go into a heap, best first.
7. **Go back** when an option in the heap is clearly better than the best one here: start clean, repeat the path to that place, continue. This needs no AI calls.
8. **Vary.** All steps done and still no crash? Try the same path again with small changes: turn the phone, leave and return, close and reopen, type odd texts, tap twice.
9. **Check.** Is it the crash from the report? Does it come back at least two times out of three from a clean start? If not, something unusual was in the path, and the search starts over.
10. **Shorten** the path, take a photo of every step, and write the answer.

## The one rule of the search
```
value = probability + 0.2 x finished steps - 0.05 x actions since the last finished step
```
The tool goes back when something in the heap is worth at least 0.3 more than the best option on the screen, because going back takes 5 to 15 seconds.

## Decisions
| Decision | Why |
|---|---|
| The AI only picks from a list | It cannot invent a button. A hidden command in a report has nothing to control |
| Our code copies exact texts from the report | The AI sometimes "translates" them: `&bsol;` became a plain backslash, which does not crash. A clearer prompt did not help in a test with 8 plans each |
| Our code keeps the checklist | AI agents often fail because they lose track of their step |
| Clean start and replay instead of "back" | Back does not undo. A deleted note stays deleted |
| Variations use no AI | The report does not contain these details, so an AI cannot know them |
| A crash is the same if the error and the nearest place in the app's code are the same | Line numbers change with every edit |
| Only virtual phones | A clean start deletes everything. The code refuses any other phone, in the one file that is allowed to talk to phones |
| Every AI answer is saved, separately per try | It saves free calls, and three tries stay three independent tries |

## The test
- **Bugs.** Real bugs from [Themis](https://github.com/the-themis-benchmarks/home) that need no internet and no login. Seven were used while building. The tool ran on the others only after the code was frozen.
- **Which bugs count.** A bug is used only if its known steps crash our own virtual phone in at least 2 of 3 tries. [LEFT_OUT.md](LEFT_OUT.md) lists every other bug with its reason.
- **Three ways, same time.** Random tapping; the same AI without going back and without variations; the full tool. Three tries of 10 minutes each. The AI ways may also use at most 100 choices per try. Waiting for the free AI limit does not count as time.
- **Same answers.** In one try, the simple AI gets the saved answer when it asks the same question as the full tool. So a lucky answer cannot make the difference between them. The full tool runs first, so the seconds saved this way help the simple AI and never ours.
- **Found** means that at least 2 of 3 tries end with the right crash. For the tool, the crash must also come back in at least 2 of 3 clean replays. Random tapping is told which crash to look for, and one lucky crash is enough.
- **The freeze.** The Git tag `final-list` holds the list of bugs, and `frozen` holds the code that was tested. If something in the test had to be repaired afterwards, it is written here.
- **Newer bugs.** An AI may have read about old bugs during its training. So there is a second, small set of bugs that were reported after 18 December 2026.

### What could make the numbers look better or worse than they are
- I corrected the *known steps* of several test bugs before the freeze, because the original scripts expected a bigger screen or existing data. For this I had to look at those bugs. The tool itself never sees the known steps.
- Checking the known steps showed faults in the tool that no practice bug had shown. I fixed these before the freeze. They work the same for every app and for all three ways:
  - "Close and reopen the app" became an action.
  - The crash reader now notices apps that show their own error page, and crashes caught by the library ACRA.
  - "Press enter" now does what the text box asks for, such as starting a search.
  - Apps that ask for the "all files" permission get it, like every other permission.
  - The phone is now really offline. On Android 7.1 the command for this was refused, and nothing noticed it. The tool now checks, and stops if the phone still has a connection.
  - Drop-down lists can be tapped. Before, they were only seen as something to scroll.
  - Apps that forbid photos of their screen no longer stop the tool.
- No prompt, search rule or number was changed because of a final bug.
- A few apps have most of the bugs. The results page shows every bug with its app.

## Limits
- Crashes only. "The colour is wrong" needs a person to judge.
- Screens that Android cannot describe, such as games and maps.
- Apps that need a login.
- The free AI limits decide how many bugs fit in a day.

## Not a new idea
Research tools such as [ReBL](https://arxiv.org/abs/2407.05165), AdbGPT and [LTGDroid](https://arxiv.org/abs/2603.29623) also repeat bugs from reports with an AI. What this project tries to do well is the part where reports are incomplete, with free tools, in a form that any project can install.
