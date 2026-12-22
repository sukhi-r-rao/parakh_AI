import { Helmet } from "react-helmet-async";

const POINTS: [string, string][] = [
  [
    "How long files stay",
    "Uploaded files are deleted within 24 hours. A result without an account is deleted after 24 hours too. If you sign in, your results stay until you delete them, but the original file still goes after 24 hours.",
  ],
  [
    "What is stored",
    "The file while it is analysed, the result, and the analysis ID. Logs hold analysis IDs only, never file contents, text you pasted, tokens or passwords.",
  ],
  [
    "Deleting",
    "Every result page has a Delete button. It removes the file, its evidence and the result, and it cannot be undone. Signed-in users can also delete their whole account, with everything saved in it, from the Account page.",
  ],
  [
    "Who sees your file",
    "Nobody outside Parakh. Every model runs on Parakh's own servers. No file or text is sent to any other company or AI service.",
  ],
  [
    "Cookies and tracking",
    "No analytics, no trackers, no adverts and no outside fonts. The only cookie is a sign-in cookie, and only if you sign in, so there is no cookie banner.",
  ],
  [
    "Improving detection",
    "A file is used to improve detection only if you tick the box that allows it. The box is unticked by default.",
  ],
];

export default function Privacy() {
  return (
    <article className="mx-auto max-w-[68ch]">
      <Helmet>
        <title>Privacy · Parakh AI</title>
      </Helmet>
      <p className="mono eyebrow">Privacy</p>
      <h1 className="serif mt-4 text-[clamp(40px,6vw,72px)] leading-none">
        What happens to your file.
      </h1>
      <dl className="mt-12 divide-y divide-line border-y border-line">
        {POINTS.map(([title, body]) => (
          <div key={title} className="grid gap-2 py-6 md:grid-cols-[200px_1fr] md:gap-8">
            <dt className="serif text-2xl">{title}</dt>
            <dd className="leading-relaxed text-ink2">{body}</dd>
          </div>
        ))}
      </dl>
    </article>
  );
}
