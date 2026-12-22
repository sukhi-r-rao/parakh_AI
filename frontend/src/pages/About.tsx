import { Helmet } from "react-helmet-async";
import { Link } from "react-router";
import research from "../content/research.json";
import { DISCLAIMER, LABELS } from "../lib/labels";

const TOC = [
  ["detectors", "How each check works"],
  ["answers", "The three answers"],
  ["data", "Data used"],
  ["research", "Research questions"],
  ["limits", "What Parakh can't do"],
  ["disclaimer", "Full disclaimer"],
] as const;

const LIMITS = [
  "Tools it has never seen. A brand-new AI generator can slip past.",
  "Partial edits. A real clip with one fake sentence added is hard to catch.",
  "Heavily compressed or re-recorded files. Forwarding and speaker playback hide the clues.",
  "Text that isn't English, and short clips. There is little to go on, so it leans towards Inconclusive.",
];

export default function About() {
  return (
    <div className="grid gap-12 lg:grid-cols-[220px_minmax(0,1fr)]">
      <Helmet>
        <title>How it works · Parakh AI</title>
      </Helmet>
      <nav aria-label="On this page" className="hidden lg:block">
        <ul className="sticky top-8 space-y-1 border-l border-line">
          {TOC.map(([id, label]) => (
            <li key={id}>
              <a
                href={`#${id}`}
                className="-ml-px block border-l border-transparent py-1.5 pl-4 text-sm text-ink2 hover:border-gold hover:text-ink"
              >
                {label}
              </a>
            </li>
          ))}
        </ul>
      </nav>

      <article className="max-w-[68ch] space-y-14 leading-relaxed [&_h2]:serif [&_h2]:text-[clamp(30px,3.4vw,44px)] [&_h2]:leading-[1.1] [&_p+p]:mt-4">
        <header>
          <p className="mono eyebrow">How it works</p>
          <h1 className="serif mt-4 text-[clamp(40px,6vw,72px)] leading-none">
            A careful process, <em>explained.</em>
          </h1>
          <p className="mt-6 text-xl text-ink2">
            Parakh is an early version. Image, video, text and voice-match checks use public models
            that this project has not tested, so they can easily be wrong. This page describes what
            the finished checks do.
          </p>
        </header>

        <section id="detectors" className="scroll-mt-8">
          <h2>How each check works</h2>
          <p className="mt-4">
            <strong>Voice notes.</strong> The recording is cut into short parts. Each part is scored
            for patterns that speech synthesis leaves behind. You see which parts looked unusual,
            not only one overall number.
          </p>
          <p>
            <strong>Family voice check.</strong> Two separate questions: does this sound like the
            same person as the genuine note, and does the voice show signs of being synthetic? A
            cloned voice can match the person and still be flagged.
          </p>
          <p>
            <strong>Photos.</strong> A model looks for signs of a fully AI-generated image and marks
            the regions that influenced it. The map shows where the model looked. It is not proof of
            editing.
          </p>
          <p>
            <strong>Videos.</strong> Faces are checked frame by frame and the audio track is checked
            separately. If they disagree, Parakh says so instead of averaging them away.
          </p>
          <p>
            <strong>Text.</strong> A clearly labelled, low-reliability estimate for English text. It
            is never proof on its own.
          </p>
        </section>

        <section id="answers" className="scroll-mt-8">
          <h2>The three answers</h2>
          <ul className="mt-4 space-y-4">
            {(["indicators_detected", "no_strong_indicators", "inconclusive"] as const).map(
              (label) => (
                <li key={label} className="border-l border-gold pl-5">
                  <strong className="serif text-2xl font-normal">{LABELS[label].text}</strong>
                </li>
              ),
            )}
          </ul>
          <p className="mt-4">
            When the evidence is not strong enough either way, Parakh says <em>Inconclusive</em>{" "}
            instead of guessing. A tool that is never unsure is a tool you shouldn&apos;t trust.
            Parakh never says a file is &quot;real&quot; or &quot;fake&quot;, because no tool can
            promise that.
          </p>
        </section>

        <section id="data" className="scroll-mt-8">
          <h2>Data used</h2>
          <p className="mt-4">
            The voice detector is being prepared on the ASVspoof 2019 logical-access set: 121,461
            recordings, split by speaker so no voice appears in both training and testing, with the
            test set made of faking methods the detector never sees in training. More datasets will
            be listed here as they are used.
          </p>
        </section>

        <section id="research" className="scroll-mt-8">
          <h2>Research questions</h2>
          <ol className="mt-4 space-y-5">
            {research.questions.map((item) => (
              <li key={item.id} className="border-t border-line pt-4">
                <p className="mono text-gold">{item.id}</p>
                <p className="serif mt-1 text-2xl">{item.question}</p>
                <p className="mt-2 text-ink2">
                  {research.status === "ready" && item.finding
                    ? item.finding
                    : "Results will appear here once the evaluation is complete."}
                </p>
              </li>
            ))}
          </ol>
        </section>

        <section id="limits" className="scroll-mt-8">
          <h2>What Parakh can&apos;t do</h2>
          <p className="mt-4">
            It can&apos;t prove who made a file or certify it as genuine, and it can&apos;t tell you
            whether a claim is true. Known weak spots:
          </p>
          <ul className="mt-4 list-disc space-y-2 pl-5">
            {LIMITS.map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ul>
        </section>

        <section id="disclaimer" className="scroll-mt-8">
          <h2>Full disclaimer</h2>
          <p className="card mt-4 p-6 text-sm">{DISCLAIMER}</p>
          <p className="mt-6">
            <Link to="/privacy" className="textlink">
              Read how files are handled
            </Link>
          </p>
        </section>
      </article>
    </div>
  );
}
