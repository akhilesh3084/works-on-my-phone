export type Way = "random" | "simple" | "full";

export type Bug = {
  id: string;
  app: string;
  set: "practice" | "final" | "newer";
  report: string;
  title: string;
  tries: Record<Way, boolean[]>;
  found: Record<Way, boolean>;
  steps?: string[];
  crash?: string;
  repeats?: number;
  choices?: number;
  seconds?: number;
  photos?: string[];
};

export type Data = {
  summary: {
    bugs: number;
    found: Record<Way, number>;
    wrong_answers: Record<Way, number>;
    full_against_random: { only_we_found: number; only_they_found: number; chance_of_luck: number };
  };
  bugs: Bug[];
};

export async function loadData(): Promise<Data> {
  const answer = await fetch(`${import.meta.env.BASE_URL}data.json`);
  if (!answer.ok) throw new Error(`The results could not be loaded (${answer.status}).`);
  return answer.json();
}
