import type { Sentiment, SourceSignalRead } from "@/lib/api/source-contract";
import { sentenceCase } from "@/components/workspace-ui";

export type SignalTags = Pick<
  SourceSignalRead,
  | "sentiment"
  | "confidence_level"
  | "salience"
  | "evidence_level"
  | "evidence_directness"
  | "time_horizon"
>;

// Green and amber: blue and red are for what a thesis makes of a signal.
const TONE: Record<Sentiment, { sign: string; look: string }> = {
  positive: { sign: "↑", look: "bg-[#dcf0e2] text-[#0b5c33]" },
  negative: { sign: "↓", look: "bg-[#fde8cc] text-[#7c4300]" },
  mixed: { sign: "↕", look: "bg-[#e7e8ea] text-ink" },
  neutral: { sign: "–", look: "bg-[#e7e8ea] text-ink" },
  unknown: { sign: "?", look: "bg-[#e7e8ea] text-ink" },
};

const TAG =
  "inline-block whitespace-nowrap rounded-[3px] px-1.5 text-[0.8125rem] font-semibold leading-[1.375rem]";

export function ToneTag({ tone }: { tone: Sentiment }) {
  const { sign, look } = TONE[tone];
  return (
    <span className={`${TAG} ${look}`}>
      <span aria-hidden>{sign}</span>{" "}
      {tone === "unknown" ? "Tone unknown" : sentenceCase(tone)}
    </span>
  );
}

export function TypeTag({ children }: { children: string }) {
  return <span className={`${TAG} bg-ink text-white`}>{children}</span>;
}

const LEVELS = ["low", "medium", "high"];

// How the model rated a signal, always in the same order, so that a list of
// them can be read down.
export function Ratings({
  tags,
  className = "",
}: {
  tags: SignalTags;
  className?: string;
}) {
  const rows = [
    ["Confidence", tags.confidence_level],
    ["Salience", tags.salience],
    ["Evidence", tags.evidence_level],
    ["Directness", tags.evidence_directness],
    ["Horizon", tags.time_horizon],
  ] as const;

  return (
    <dl className={`text-[0.9375rem] leading-6 ${className}`}>
      {rows.map(([name, value]) => {
        const level = LEVELS.indexOf(value ?? "");
        return (
          <div key={name} className="grid grid-cols-[6rem_minmax(0,1fr)]">
            <dt className="text-muted">{name}</dt>
            <dd className="flex items-center gap-2 font-semibold">
              {sentenceCase(value ?? "not recorded")}
              {level < 0 ? null : (
                <span aria-hidden className="flex gap-0.5">
                  {LEVELS.map((step, index) => (
                    <span
                      key={step}
                      className={`h-2 w-3 ${index <= level ? "bg-ink" : "bg-line"}`}
                    />
                  ))}
                </span>
              )}
            </dd>
          </div>
        );
      })}
    </dl>
  );
}
