import raw from "@/api/data/portfolio.json";

export type ProjectStatus = "Shipped" | "In progress" | "Learning";

export interface Link {
  label: string;
  url: string;
}

export interface Profile {
  name: string;
  handle: string;
  role: string;
  location: string;
  summary: string;
  longSummary: string;
  yearsExperience: number;
  availability: string;
  email: string;
  links: Link[];
}

export interface Capability {
  id: string;
  title: string;
  body: string;
  items: string[];
}

export interface Certification {
  name: string;
  status: string;
}

export interface Project {
  slug: string;
  title: string;
  tagline: string;
  description: string;
  highlights: string[];
  stack: string[];
  domains: string[];
  status: ProjectStatus;
  featured: boolean;
  repo: string | null;
  demo: string | null;
  year: number;
}

export interface Portfolio {
  profile: Profile;
  capabilities: Capability[];
  certifications: Certification[];
  projects: Project[];
}

/** The same JSON file FastAPI serves — one source of truth for the whole site. */
export const portfolio = raw as Portfolio;

/** Prefix site-relative URLs with the GitHub Pages base path when exporting statically. */
export function withBase(url: string): string {
  const base = process.env.NEXT_PUBLIC_BASE_PATH || "";
  return url.startsWith("/") && !url.startsWith("//") ? `${base}${url}` : url;
}
