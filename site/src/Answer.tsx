import { useEffect, useState } from "react";
import type { Bug } from "./data";

const PAUSE = 1600; // milliseconds per step while playing

/** One answer of the tool: its steps on the left, a photo of the chosen step on the right. */
export function Answer({ bug, autoplay = false }: { bug: Bug; autoplay?: boolean }) {
  const steps = (bug.steps ?? []).slice(1); // the first step, opening the app, has no photo
  const photos = bug.photos ?? [];
  const [shown, setShown] = useState(0);
  const [playing, setPlaying] = useState(() => autoplay && !matchMedia("(prefers-reduced-motion: reduce)").matches);

  useEffect(() => {
    if (!playing) return;
    const timer = setTimeout(() => setShown((shown + 1) % photos.length), shown === photos.length - 1 ? PAUSE * 2 : PAUSE);
    return () => clearTimeout(timer);
  }, [playing, shown, photos.length]);

  function choose(step: number) {
    setPlaying(false);
    setShown(step);
  }

  return (
    <div className="answer">
      <div>
        <ol className="steps">
          {steps.map((step, number) => (
            <li key={number}>
              <button aria-current={number === shown ? "step" : undefined} onClick={() => choose(number)}>
                {step}
              </button>
            </li>
          ))}
        </ol>
        <p className="crash">
          It crashes: <code>{bug.crash}</code>
        </p>
        {photos.length > 1 && (
          <button className="play" onClick={() => setPlaying(!playing)}>
            {playing ? "Pause" : "Play the steps"}
          </button>
        )}
      </div>
      <figure className="phone">
        {photos.map((photo, number) => (
          <img
            key={photo}
            src={import.meta.env.BASE_URL + photo}
            alt={number === shown ? `The phone at this step: ${steps[number]}` : ""}
            hidden={number !== shown}
            loading={autoplay ? "eager" : "lazy"}
          />
        ))}
      </figure>
    </div>
  );
}
