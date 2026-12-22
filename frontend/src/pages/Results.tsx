import { useMutation, useQuery } from "@tanstack/react-query";
import { Download, Info, Trash2 } from "lucide-react";
import { lazy, Suspense, useState } from "react";
import { Link, useNavigate, useParams } from "react-router";
import {
  deleteAnalysis,
  getAnalysis,
  type AnalysisResult,
  type DetectorResult,
  type Label,
  getReport,
  sendFeedback,
} from "../api/client";
import { maySignIn } from "../api/session";
import { forget, tokenFor } from "../api/tokens";
import Seal from "../components/Seal";
import { fileSize } from "../lib/format";
import { kindOf } from "../lib/kinds";
import StatusIcon, { StatusPill } from "../components/StatusIcon";
import {
  band,
  DETECTOR_NAMES,
  DISCLAIMER,
  DISCLAIMER_SHORT,
  LABELS,
  TEXT_WARNING,
  VOICE_ADVICE,
} from "../lib/labels";

// The viewers carry the chart and waveform libraries, so load them only when needed.
const ImageEvidence = lazy(() => import("../components/evidence/ImageEvidence"));
const AudioEvidence = lazy(() => import("../components/evidence/AudioEvidence"));
const VideoEvidence = lazy(() => import("../components/evidence/VideoEvidence"));

const PARTS: Record<string, string> = {
  video_face: "the video",
  video_frames: "the video frames",
  audio_spoof: "the audio",
};

export default function Results() {
  const id = useParams().id!;
  // Opened from history there is no analysis token: the sign-in proves ownership instead.
  const token = tokenFor(id) ?? (maySignIn() ? "" : null);
  const result = useQuery({
    queryKey: ["analysis", id],
    queryFn: () => getAnalysis(id, token!),
    enabled: token !== null,
    retry: false,
  });

  if (token === null || result.isError) {
    return (
      <section className="panel mx-auto mt-10 max-w-xl space-y-4 p-8">
        <h1 className="text-2xl font-semibold tracking-tight">Result not available</h1>
        <p role="alert" className="text-ink2">
          {result.error?.message ??
            "Without signing in, a result can only be opened in the browser tab that created it, for 24 hours."}
        </p>
        <Link to="/analyse" className="abtn abtn-primary">
          New check
        </Link>
      </section>
    );
  }
  if (result.isPending) return <div className="skeleton mx-auto h-72 max-w-5xl" />;
  return <Report result={result.data} token={token} />;
}

export function headline(result: AnalysisResult): { text: string; label: Label; tone: string } {
  if (result.modality === "voice_check") {
    // Only a detection is coloured: a green card would reassure someone facing a scam.
    const label: Label =
      result.overall.label === "indicators_detected" ? "indicators_detected" : "inconclusive";
    return { text: result.overall.summary, label, tone: LABELS[label].tone };
  }
  const label = result.overall.label;
  const shown = LABELS[label];
  if (result.overall.disagreement) {
    const parts = result.findings
      .filter((finding) => finding.label === "indicators_detected")
      .map((finding) => PARTS[finding.detector] ?? finding.detector);
    return { text: `${shown.text} in ${parts.join(" and ")}`, label, tone: shown.tone };
  }
  return { text: shown.text, label, tone: shown.tone };
}

export function Report({ result, token }: { result: AnalysisResult; token: string }) {
  const pdf = useMutation({
    mutationFn: async () => {
      const file = await getReport(result.analysis_id, token);
      const link = document.createElement("a");
      link.href = URL.createObjectURL(file);
      link.download = `parakh-report-${result.analysis_id}.pdf`;
      link.click();
      setTimeout(() => URL.revokeObjectURL(link.href), 10000);
    },
  });
  const shown = headline(result);
  const warnings = result.warning_messages ?? {};
  const mock = "mock_result" in warnings;
  // Some checks may be real while others are still placeholders (e.g. a video's sound).
  const partlyReal = result.findings.some(
    (finding) => !(finding.warnings ?? []).includes("mock_result"),
  );
  const voice = result.modality === "voice_check";
  const [full, setFull] = useState(false);
  const hasEvidence =
    result.status !== "failed" &&
    result.modality !== "text" &&
    result.findings.some(
      (finding) => (finding.evidence ?? []).length > 0 || result.input.media_url,
    );
  const strongest = result.findings.find((finding) => finding.detector !== "speaker_match");
  const kind = kindOf(result.modality);
  const KindIcon = kind.icon;

  return (
    <div>
      {mock && (
        <p role="alert" className="mb-3 flex gap-3 text-sm text-ink2">
          <Info size={20} strokeWidth={1.5} className="mt-px flex-none" aria-hidden="true" />
          {partlyReal ? (
            <span>
              <strong className="font-semibold text-ink">Part of this is a placeholder.</strong> At
              least one check below (marked as a demonstration) is made up. Do not rely on it.
            </span>
          ) : (
            <span>
              <strong className="font-semibold text-ink">Demonstration only.</strong> No model has
              analysed this file. The result below is made up to show how the screens work. Do not
              rely on it.
            </span>
          )}
        </p>
      )}

      <header className="mb-6 flex flex-wrap items-center justify-between gap-4">
        <div className="min-w-0">
          <p className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-ink3">
            <KindIcon size={14} aria-hidden="true" />
            {kind.label}
          </p>
          <p className="mt-1 truncate text-lg font-semibold">
            {result.modality === "text" ? "Pasted text" : result.input.filename_display}
          </p>
          <p className="text-sm text-ink2">
            {new Date(result.created_at).toLocaleString("en-IN", {
              dateStyle: "medium",
              timeStyle: "short",
            })}
            {result.input.duration_s ? ` · ${result.input.duration_s} s` : ""} ·{" "}
            {fileSize(result.input.size_bytes)}
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <button
            className="abtn abtn-primary"
            disabled={pdf.isPending}
            onClick={() => pdf.mutate()}
          >
            <Download size={16} strokeWidth={1.75} aria-hidden="true" />
            {pdf.isPending ? "Preparing PDF…" : "Download PDF report"}
          </button>
          <WrongResult id={result.analysis_id} token={token} />
          <Remove id={result.analysis_id} token={token} />
        </div>
        {pdf.error && (
          <p role="alert" className="basis-full text-sm text-ind">
            {pdf.error.message}
          </p>
        )}
      </header>

      <section
        aria-label="Assessment"
        className="panel grid overflow-hidden md:grid-cols-[1fr_280px]"
      >
        <div className="p-6 md:p-8">
          <h1
            className={`flex items-start gap-4 text-[clamp(26px,3.4vw,38px)] font-semibold leading-[1.1] tracking-tight ${shown.tone}`}
          >
            <span className="mt-0.5 grid size-12 flex-none place-items-center rounded-2xl bg-current/10">
              <StatusIcon label={shown.label} size={26} />
            </span>
            <span className="pt-1">{shown.text}</span>
          </h1>
          {!voice && (
            <p className="mt-4 max-w-[56ch] text-base leading-relaxed text-ink md:text-lg">
              {result.overall.summary}
            </p>
          )}
          <p className="mt-6 max-w-[74ch] border-t border-line pt-4 text-sm text-ink2">
            {full ? DISCLAIMER : DISCLAIMER_SHORT}{" "}
            <button
              type="button"
              aria-expanded={full}
              onClick={() => setFull(!full)}
              className="font-medium text-ink underline underline-offset-4"
            >
              {full ? "Show less" : "Read full disclaimer"}
            </button>
          </p>
        </div>
        <div className="flex flex-col items-center justify-center gap-1 border-t border-line bg-sunken/70 p-6 text-center md:border-l md:border-t-0">
          <div className="w-full max-w-[200px]">
            <Seal label={shown.label} />
          </div>
          {strongest && strongest.label !== "failed" && (
            <>
              <span className="mt-2 text-xs font-semibold uppercase tracking-wider text-ink3">
                Score band
              </span>
              <span className="text-2xl font-semibold tracking-tight">
                {band(strongest.calibrated_probability, strongest.detector)}
              </span>
            </>
          )}
        </div>
      </section>

      <div
        className={`mt-8 grid items-start gap-6 ${hasEvidence || result.modality === "text" || voice ? "lg:grid-cols-[minmax(0,1fr)_340px]" : ""}`}
      >
        {(hasEvidence || result.modality === "text" || voice) && (
          <div className="min-w-0 space-y-6">
            {result.modality === "text" && (
              <p className="panel p-5 text-sm">
                <strong className="mr-2 font-semibold text-gold">Low reliability</strong>
                {TEXT_WARNING}
              </p>
            )}
            {voice && (
              <p className="panel border-gold p-5">
                <strong className="mb-2 block font-semibold text-gold">What to do</strong>
                {VOICE_ADVICE}
              </p>
            )}
            <Suspense fallback={<div className="skeleton h-64" />}>
              <Evidence result={result} token={token} />
            </Suspense>
          </div>
        )}
        <aside className="min-w-0 space-y-6">
          {result.overall.disagreement && (
            <p className="panel border-gold p-4 text-sm">
              <strong className="font-semibold">The findings disagree.</strong> The video and the
              audio point different ways, so read each one below.
            </p>
          )}
          {result.findings.map((finding) => (
            <Finding key={finding.detector} finding={finding} />
          ))}
          <section className="panel p-6">
            <h2 className="text-base font-semibold tracking-tight">Provenance</h2>
            <Provenance value={result.provenance} />
            <p className="mt-3 text-sm text-ink2">
              Metadata can be faked or stripped, so it is only one clue.
            </p>
          </section>
          <section className="panel p-6">
            <h2 className="text-base font-semibold tracking-tight">Warnings</h2>
            {Object.keys(warnings).length === 0 ? (
              <p className="mt-3 text-sm">None.</p>
            ) : (
              <ul className="mt-3 space-y-2 text-sm">
                {Object.entries(warnings).map(([code, message]) => (
                  <li key={code}>{message}</li>
                ))}
              </ul>
            )}
          </section>
        </aside>
      </div>

      <footer className="mt-10 flex flex-wrap gap-x-8 gap-y-1 border-t border-line pt-5 text-xs text-ink2">
        {result.findings.map((finding) => (
          <span key={finding.detector}>
            Model: {finding.model_name} {finding.model_version}
          </span>
        ))}
        <span>Analysis: {result.analysis_id}</span>
        <span>Created: {new Date(result.created_at).toLocaleString("en-IN")}</span>
        <span className="break-all">
          SHA-256: {result.input.sha256.slice(0, 8)}…{result.input.sha256.slice(-4)}
        </span>
      </footer>
    </div>
  );
}

const CREDENTIALS: Record<string, string> = {
  found: "Present in this file",
  found_invalid: "Present, but it does not check out",
  none_found: "None in this file",
  unreadable: "Could not be read",
  not_applicable: "Text has no file metadata",
  not_checked: "Not checked",
};

function Provenance({ value }: { value: AnalysisResult["provenance"] }) {
  const tags = value.ai_tool_tags ?? [];
  const rows = [
    ["Content credentials (C2PA)", CREDENTIALS[value.c2pa] ?? value.c2pa],
    ...(value.c2pa_issuer ? [["Signed by", value.c2pa_issuer]] : []),
    ...(value.c2pa === "not_applicable" || value.c2pa === "not_checked"
      ? []
      : [
          ["Software named in the file", value.exif_software ?? "None found"],
          ["AI tools named in the file", tags.length ? tags.join(", ") : "None found"],
        ]),
  ];
  return (
    <dl className="mt-3 space-y-2 text-sm">
      {rows.map(([term, detail]) => (
        <div key={term}>
          <dt className="text-ink2">{term}</dt>
          <dd className="break-words font-medium">{detail}</dd>
        </div>
      ))}
    </dl>
  );
}

function Finding({ finding }: { finding: DetectorResult }) {
  const [open, setOpen] = useState(false);
  return (
    <section className="panel p-6" aria-label={DETECTOR_NAMES[finding.detector]}>
      <h2 className="text-base font-semibold tracking-tight">{DETECTOR_NAMES[finding.detector]}</h2>
      <p className="mt-3">
        <StatusPill label={finding.label} />
      </p>
      {finding.detector !== "speaker_match" && (
        <p className="mt-3 text-sm">
          Score band:{" "}
          <strong className="font-semibold">
            {band(finding.calibrated_probability, finding.detector)}
          </strong>
        </p>
      )}
      <button
        type="button"
        aria-expanded={open}
        onClick={() => setOpen(!open)}
        className="mt-2 text-sm font-medium underline underline-offset-4"
      >
        {open ? "Hide details" : "Show details"}
      </button>
      {open && (
        <dl className="mt-2 grid grid-cols-[1fr_auto] gap-x-4 gap-y-2 text-[13px]">
          <dt className="text-ink2">Calibrated probability</dt>
          <dd className="font-mono text-xs">{finding.calibrated_probability.toFixed(2)}</dd>
          <dt className="text-ink2">Prediction set</dt>
          <dd className="font-mono text-xs">{`{${finding.prediction_set.join(", ")}}`}</dd>
          <dt className="text-ink2">α</dt>
          <dd className="font-mono text-xs">{finding.alpha}</dd>
          <dt className="text-ink2">Unfamiliar input (OOD)</dt>
          <dd className="font-mono text-xs">{finding.ood_flag ? "Yes" : "No"}</dd>
        </dl>
      )}
    </section>
  );
}

function Evidence({ result, token }: { result: AnalysisResult; token: string }) {
  const evidence = result.findings.flatMap((finding) => finding.evidence ?? []);
  const segments = evidence.filter((item) => item.type === "segment");
  const frames = evidence.filter((item) => item.type === "frame");
  const spectrogram = evidence.find((item) => item.type === "spectrogram");
  const heatmap = evidence.find((item) => item.type === "heatmap");
  const { media_url, reference_url } = result.input;

  if (result.modality === "text" || result.status === "failed") return null;

  return (
    <section className="panel p-5 md:p-6">
      <h2 className="text-base font-semibold tracking-tight">Evidence</h2>
      <div className="mt-5">
        {result.modality === "image" && (
          <ImageEvidence imageUrl={media_url} heatmapUrl={heatmap?.url} token={token} />
        )}
        {result.modality === "video" && (
          <VideoEvidence videoUrl={media_url} frames={frames} token={token} />
        )}
        {(result.modality === "audio" || result.modality === "voice_check") && (
          <div className="space-y-8">
            {result.modality === "voice_check" && (
              <AudioEvidence title="Reference" audioUrl={reference_url} token={token} />
            )}
            <AudioEvidence
              title={result.modality === "voice_check" ? "Suspicious" : "Recording"}
              audioUrl={media_url}
              spectrogramUrl={spectrogram?.url}
              segments={segments}
              token={token}
            />
          </div>
        )}
      </div>
    </section>
  );
}

function WrongResult({ id, token }: { id: string; token: string }) {
  const [open, setOpen] = useState(false);
  const [comment, setComment] = useState("");
  const [allow, setAllow] = useState(false);
  const send = useMutation({
    mutationFn: () => sendFeedback(id, token, { verdict: "wrong", comment, allow_training: allow }),
  });

  if (send.isSuccess) return <p className="text-sm text-ink2">Thank you. Your report was saved.</p>;
  if (!open)
    return (
      <button className="abtn abtn-outline" onClick={() => setOpen(true)}>
        Report wrong result
      </button>
    );
  return (
    <form
      className="panel mt-2 grid w-full basis-full gap-4 p-5"
      onSubmit={(event) => {
        event.preventDefault();
        send.mutate();
      }}
    >
      <label className="text-sm font-medium">
        What was wrong? (optional)
        <textarea
          value={comment}
          maxLength={1000}
          onChange={(event) => setComment(event.target.value)}
          className="field mt-2 min-h-24"
        />
      </label>
      <label className="flex items-start gap-2 text-sm text-ink2">
        <input type="checkbox" checked={allow} onChange={() => setAllow(!allow)} className="mt-1" />
        Allow Parakh AI to use this file to improve detection
      </label>
      {send.error && (
        <p role="alert" className="text-sm text-gold">
          {send.error.message}
        </p>
      )}
      <div className="flex gap-3">
        <button className="abtn abtn-primary" disabled={send.isPending}>
          {send.isPending ? "Sending…" : "Send report"}
        </button>
        <button type="button" className="abtn abtn-outline" onClick={() => setOpen(false)}>
          Cancel
        </button>
      </div>
    </form>
  );
}

function Remove({ id, token }: { id: string; token: string }) {
  const navigate = useNavigate();
  const [confirming, setConfirming] = useState(false);
  const remove = useMutation({
    mutationFn: () => deleteAnalysis(id, token),
    onSuccess: () => {
      forget(id);
      navigate("/analyse");
    },
  });

  return confirming ? (
    <span className="flex flex-wrap items-center gap-3">
      <span className="text-sm">Delete the file and result for good? This cannot be undone.</span>
      <button className="abtn abtn-danger" onClick={() => remove.mutate()}>
        Yes, delete
      </button>
      <button className="abtn abtn-ghost abtn-s" onClick={() => setConfirming(false)}>
        Keep it
      </button>
      {remove.isError && <span role="alert">{remove.error.message}</span>}
    </span>
  ) : (
    <button className="abtn abtn-outline" onClick={() => setConfirming(true)}>
      <Trash2 size={18} strokeWidth={1.5} aria-hidden="true" />
      Delete
    </button>
  );
}
