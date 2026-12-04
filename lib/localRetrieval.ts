/**
 * In-browser port of api/_lib/retrieval.py, used when the FastAPI service is not
 * reachable (e.g. a static GitHub Pages deployment). Kept intentionally small.
 */
import { portfolio } from "./content";
import type { AskResult, AskSource } from "./api";

const STOPWORDS = new Set(
  `a an and are as at be by can carl do does for from has have he his how i in is it its me my of on or so tell that the their them this to was what when where which who why will with you your about any did there were project projects use uses used using built build work worked know`.split(
    /\s+/,
  ),
);

const SYNONYMS: Record<string, string[]> = {
  ai: ["rag", "llm", "agentic", "fine", "tuning"],
  ml: ["ai", "fine", "tuning"],
  llm: ["llms", "rag", "fine", "tuning"],
  backend: ["fastapi", "api", "python", "server"],
  frontend: ["react", "typescript", "next.js"],
  cad: ["cae", "cam", "gearhead"],
  fea: ["calculix", "prepomax", "finite", "element"],
  devops: ["ci", "cd", "jenkins", "docker"],
  cicd: ["jenkins", "pipelines"],
  dotnet: ["net", "asp.net", "c#"],
  database: ["postgresql"],
  postgres: ["postgresql"],
  cloud: ["azure", "oracle", "vercel"],
  experience: ["years", "engineering"],
  hire: ["open", "roles", "availability"],
  contact: ["email", "github", "linkedin"],
  ocr: ["hangtag", "sku", "pdf"],
  certified: ["certification"],
  certifications: ["certification"],
  certs: ["certification"],
};

const TOKEN_RE = /[a-z0-9]+(?:[.+#][a-z0-9]+)*/g;

function tokenize(text: string): string[] {
  return (text.toLowerCase().match(TOKEN_RE) ?? []).filter((t) => !STOPWORDS.has(t));
}

interface Passage {
  id: string;
  kind: AskSource["kind"];
  title: string;
  answer: string;
  tokens: string[];
}

function firstSentences(text: string, n: number) {
  return text.trim().split(/(?<=[.!?])\s+/).slice(0, n).join(" ");
}

function buildPassages(): Passage[] {
  const { profile: p, capabilities, certifications, projects } = portfolio;
  const list: (Omit<Passage, "tokens"> & { text: string })[] = [];
  list.push({
    id: "profile",
    kind: "profile",
    title: `${p.name}, ${p.role}`,
    text: [p.name, p.role, p.location, p.summary, p.longSummary, p.availability, `${p.yearsExperience} years experience`].join(" "),
    answer: `${p.longSummary} Currently: ${p.availability.toLowerCase()}.`,
  });
  list.push({
    id: "contact",
    kind: "profile",
    title: "Contact",
    text: `contact email reach hire ${p.email} ${p.links.map((l) => `${l.label} ${l.url}`).join(" ")}`,
    answer: `You can reach ${p.name} at ${p.email}, or use the contact form at the bottom of this page.`,
  });
  for (const c of capabilities) {
    list.push({
      id: `capability:${c.id}`,
      kind: "capability",
      title: c.title,
      text: `${c.title} ${c.title} ${c.body} ${c.items.join(" ")}`,
      answer: `${c.title}: ${c.body} Tools: ${c.items.join(", ")}.`,
    });
  }
  for (const cert of certifications) {
    list.push({
      id: `cert:${cert.name}`,
      kind: "certification",
      title: cert.name,
      text: `certification certificate exam microsoft ${cert.name} ${cert.status}`,
      answer: `Certification: ${cert.name} (${cert.status.toLowerCase()}).`,
    });
  }
  for (const pr of projects) {
    list.push({
      id: `project:${pr.slug}`,
      kind: "project",
      title: pr.title,
      text: [pr.title, pr.title, pr.tagline, pr.description, pr.highlights.join(" "), pr.stack.join(" "), pr.domains.join(" "), pr.status, "project"].join(" "),
      answer:
        `${pr.title} (${pr.status.toLowerCase()}): ${pr.tagline} ${firstSentences(pr.description, 2)}` +
        (pr.stack.length ? ` Stack: ${pr.stack.join(", ")}.` : ""),
    });
  }
  return list.map(({ text, ...rest }) => ({ ...rest, tokens: tokenize(text) }));
}

let cache: { passages: Passage[]; tfs: Map<string, number>[]; idf: Map<string, number>; avgdl: number } | null = null;

function index() {
  if (cache) return cache;
  const passages = buildPassages();
  const tfs = passages.map((p) => {
    const m = new Map<string, number>();
    for (const t of p.tokens) m.set(t, (m.get(t) ?? 0) + 1);
    return m;
  });
  const df = new Map<string, number>();
  for (const tf of tfs) for (const t of tf.keys()) df.set(t, (df.get(t) ?? 0) + 1);
  const n = passages.length;
  const idf = new Map<string, number>();
  for (const [t, d] of df) idf.set(t, Math.log(1 + (n - d + 0.5) / (d + 0.5)));
  const avgdl = passages.reduce((s, p) => s + p.tokens.length, 0) / Math.max(n, 1);
  cache = { passages, tfs, idf, avgdl };
  return cache;
}

const LOOKUP_INTENT =
  /\b(which|what|any)\b.*\b(projects?|apps?)\b|\bbuilt with\b|\bwritten in\b|\b(using|uses?)\b/i;

/** Mirrors stack_lookup() in api/_lib/retrieval.py. */
function stackLookup(question: string): { tech: string; slugs: string[] } | null {
  if (!LOOKUP_INTENT.test(question)) return null;
  const q = new Set(question.toLowerCase().match(TOKEN_RE) ?? []);
  const labels = new Map<string, string>();
  for (const p of portfolio.projects) for (const s of p.stack) if (!labels.has(s.toLowerCase())) labels.set(s.toLowerCase(), s);
  let best: { tech: string; key: string; slugs: string[] } | null = null;
  for (const [key, label] of labels) {
    const toks = key.match(TOKEN_RE) ?? [];
    if (!toks.length || !toks.every((t) => q.has(t))) continue;
    if (best && key.length <= best.key.length) continue;
    best = {
      tech: label,
      key,
      slugs: portfolio.projects.filter((p) => p.stack.some((s) => s.toLowerCase() === key)).map((p) => p.slug),
    };
  }
  return best && { tech: best.tech, slugs: best.slugs };
}

export function localAsk(question: string, k = 3): AskResult {
  const { passages, tfs, idf, avgdl } = index();
  const lookup = stackLookup(question);
  if (lookup) {
    const titles = lookup.slugs.map((s) => portfolio.projects.find((p) => p.slug === s)!.title);
    const listed = titles.length === 1 ? titles[0] : `${titles.slice(0, -1).join(", ")} and ${titles.at(-1)}`;
    return {
      answer: `${titles.length} ${titles.length === 1 ? "project uses" : "projects use"} ${lookup.tech}: ${listed}.`,
      sources: lookup.slugs.map((s, i) => ({
        id: `project:${s}`,
        title: titles[i],
        kind: "project" as const,
        score: 1,
      })),
      mode: "browser",
    };
  }
  const terms = tokenize(question);
  const expanded = [...terms, ...terms.flatMap((t) => SYNONYMS[t] ?? [])];
  const k1 = 1.4;
  const b = 0.75;
  const scored = passages
    .map((p, i) => {
      let score = 0;
      for (const t of expanded) {
        const f = tfs[i].get(t);
        if (!f) continue;
        const w = terms.includes(t) ? 1 : 0.5;
        score += (w * (idf.get(t) ?? 0) * f * (k1 + 1)) / (f + k1 * (1 - b + (b * p.tokens.length) / avgdl));
      }
      return { p, score };
    })
    .filter((x) => x.score > 0)
    .sort((a, b2) => b2.score - a.score)
    .slice(0, k);

  if (!scored.length) {
    return {
      answer: `Nothing on this site covers that. Try asking about ${portfolio.profile.name}'s projects, stack or experience — or send a message with the contact form.`,
      sources: [],
      mode: "browser",
    };
  }
  const [best, ...rest] = scored;
  const related = rest.filter((x) => x.score >= best.score * 0.5 && x.p.kind === "project").map((x) => x.p.title);
  return {
    answer: best.p.answer + (related.length ? ` Related: ${related.join(", ")}.` : ""),
    sources: scored.map(({ p, score }) => ({ id: p.id, title: p.title, kind: p.kind, score: Math.round(score * 100) / 100 })),
    mode: "browser",
  };
}
