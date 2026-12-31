import type { Bug, Data, Way } from "./data";
import { Answer } from "./Answer";

const WAYS: { way: Way; name: string; about: string }[] = [
  { way: "full", name: "This tool", about: "follows the report, goes back when lost, tries small variations" },
  { way: "simple", name: "AI without the search", about: "same AI, but never goes back and never varies" },
  { way: "random", name: "Random tapping", about: "same time, no thinking" },
];

/** Bars from 0 to all bugs, longest possible bar = every bug found. */
export function Bars({ summary }: { summary: Data["summary"] }) {
  return (
    <dl className="bars">
      {WAYS.map(({ way, name, about }) => (
        <div key={way} className={way === "full" ? "ours" : undefined}>
          <dt>
            {name} <span>{about}</span>
          </dt>
          <dd>
            <i style={{ width: `${(100 * summary.found[way]) / summary.bugs}%` }} />
            <b>
              {summary.found[way]} <span>of {summary.bugs}</span>
            </b>
          </dd>
        </div>
      ))}
    </dl>
  );
}

export function BugList({ bugs }: { bugs: Bug[] }) {
  return (
    <div className="bugs">
      <div className="head" aria-hidden="true">
        <span>Bug report</span>
        {WAYS.map(({ way, name }) => (
          <span key={way}>{name}</span>
        ))}
      </div>
      {bugs.map((bug) => (
        <Row key={bug.id} bug={bug} />
      ))}
    </div>
  );
}

function Row({ bug }: { bug: Bug }) {
  const line = (
    <>
      <span className="title">
        {bug.title} <small>{bug.app}</small>
      </span>
      {WAYS.map(({ way, name }) => (
        <Tries key={way} name={name} tries={bug.tries[way]} />
      ))}
    </>
  );
  const source = (
    <a className="source" href={bug.report}>
      Read the original report
    </a>
  );
  return (
    <details>
      <summary>{line}</summary>
      {bug.steps ? <Answer bug={bug} /> : <p className="nothing">The tool did not find this one.</p>}
      {source}
    </details>
  );
}

/** Three marks, one per try. A full mark means that this try found the crash. */
function Tries({ name, tries }: { name: string; tries: boolean[] }) {
  const right = tries.filter(Boolean).length;
  return (
    <span className="tries" role="img" aria-label={`${name}: ${right} of ${tries.length} tries found it`}>
      {tries.map((found, number) => (
        <i key={number} className={found ? "yes" : "no"} />
      ))}
    </span>
  );
}
