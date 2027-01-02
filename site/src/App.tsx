import { useEffect, useState } from "react";
import { Answer } from "./Answer";
import { loadData, type Data } from "./data";
import { Bars, BugList } from "./Results";

const CODE = "https://github.com/akhilesh3084/works-on-my-phone";
const SHOWN_FIRST = "amazefilemanager-1837"; // one of the vaguest reports

export function App() {
  const [data, setData] = useState<Data>();
  const [problem, setProblem] = useState("");
  useEffect(() => {
    loadData().then(setData, (error: Error) => setProblem(error.message));
  }, []);

  if (problem) return <main className="message">{problem} Please reload the page.</main>;
  if (!data) return <main className="message">Loading the results…</main>;

  const example = data.bugs.find((bug) => bug.id === SHOWN_FIRST && bug.steps);
  const tested = data.bugs.filter((bug) => bug.set === "final");
  const newer = data.bugs.filter((bug) => bug.set === "newer");
  const practice = data.bugs.filter((bug) => bug.set === "practice");
  const { found, bugs, full_against_random: luck } = data.summary;

  return (
    <main>
      <header>
        <p className="name">Works On My Phone</p>
        <h1>From “it crashes” to the exact steps.</h1>
        <p className="lead">
          A user reports a crash. The developer tries it, and it works fine. This tool reads the report, uses the app on a
          virtual Android phone, and comes back with the steps that make it crash.
        </p>
        <p>
          <a className="button" href={CODE}>
            Code and guide on GitHub
          </a>
        </p>
      </header>

      {example && (
        <section aria-labelledby="example">
          <h2 id="example">A real answer</h2>
          <blockquote>“{example.title}”</blockquote>
          <Answer bug={example} autoplay />
        </section>
      )}

      <section aria-labelledby="result">
        <h2 id="result">
          It found {found.full} of {bugs} real bugs
        </h2>
        <p>
          Every bug is a real crash from a public Android app. The list was locked before the test. Each way got 3 tries of
          10 minutes per bug, and a bug counts when at least 2 tries find the right crash.
        </p>
        <Bars summary={data.summary} />
        <p className="note">
          It found {luck.only_we_found} bugs that random tapping missed, and missed {luck.only_they_found} that random
          tapping found. If both were equally good, a gap like this would appear in {percent(luck.chance_of_luck)} of such
          tests. Random tapping was told which crash to look for. The tool was not.
        </p>
      </section>

      <section aria-labelledby="bugs">
        <h2 id="bugs">Every bug, found or not</h2>
        <p>One mark per try. Open a row to see the steps.</p>
        <BugList bugs={tested} />
        {newer.length > 0 && (
          <>
            <h3>Reported after 18 December 2026</h3>
            <p>The AI may remember old bugs from its training. It cannot remember these.</p>
            <BugList bugs={newer} />
          </>
        )}
        {practice.length > 0 && (
          <>
            <h3>Used for practice</h3>
            <p>I improved the tool with these, so they do not count.</p>
            <BugList bugs={practice} />
          </>
        )}
      </section>

      <section aria-labelledby="limits">
        <h2 id="limits">What it cannot do</h2>
        <ul>
          <li>It looks for crashes only, not for wrong colours or wrong numbers.</li>
          <li>It has no accounts and no internet, so it cannot repeat a crash that needs a login or a server.</li>
          <li>It reads the text on the screen. Games, maps and icons without a description are hard for it.</li>
          <li>
            The idea is not new. Researchers have built similar tools, and Expo sells one for its own apps. This one is
            free, works with any Android app file, and is built for reports that leave steps out.
          </li>
        </ul>
      </section>
    </main>
  );
}

function percent(chance: number): string {
  return chance < 0.001 ? "below 0.1%" : `${(chance * 100).toFixed(1)}%`;
}
