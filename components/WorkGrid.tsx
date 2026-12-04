"use client";

import { useMemo, useState } from "react";
import type { Project } from "@/lib/content";

const STATUS_CLASS: Record<Project["status"], string> = {
  Shipped: "status--shipped",
  "In progress": "status--wip",
  Learning: "status--learning",
};

export function WorkGrid({ projects }: { projects: Project[] }) {
  const domains = useMemo(() => {
    const counts = new Map<string, number>();
    for (const p of projects) for (const d of p.domains) counts.set(d, (counts.get(d) ?? 0) + 1);
    return [...counts.entries()].sort((a, b) => b[1] - a[1]);
  }, [projects]);

  const [filter, setFilter] = useState<string | null>(null);
  const visible = filter ? projects.filter((p) => p.domains.includes(filter)) : projects;

  return (
    <>
      <div className="filters" role="group" aria-label="Filter projects by area">
        <button type="button" className="chip" aria-pressed={filter === null} onClick={() => setFilter(null)}>
          All <span className="chip__count">{projects.length}</span>
        </button>
        {domains.map(([d, n]) => (
          <button key={d} type="button" className="chip" aria-pressed={filter === d} onClick={() => setFilter(d)}>
            {d} <span className="chip__count">{n}</span>
          </button>
        ))}
      </div>

      <ul className="work">
        {visible.map((p) => (
          <li key={p.slug} id={p.slug} className={`card${p.featured ? " card--featured" : ""}`}>
            <article>
              <p className={`status ${STATUS_CLASS[p.status]}`}>
                <span className="status__mark" aria-hidden="true" />
                {p.status}
                <span className="status__year">{p.year}</span>
              </p>
              <h3 className="card__title">{p.title}</h3>
              <p className="card__tagline">{p.tagline}</p>
              {p.featured && <p className="card__desc">{p.description}</p>}
              {p.highlights.length > 0 && (
                <ul className="card__highlights">
                  {(p.featured ? p.highlights : p.highlights.slice(0, 2)).map((h) => (
                    <li key={h}>{h}</li>
                  ))}
                </ul>
              )}
              <ul className="card__stack" aria-label="Built with">
                {p.stack.map((s) => (
                  <li key={s}>{s}</li>
                ))}
              </ul>
              {(p.repo || p.demo) && (
                <p className="card__links">
                  {p.repo && (
                    <a href={p.repo} target="_blank" rel="noreferrer">
                      View code
                    </a>
                  )}
                  {p.demo && (
                    <a href={p.demo} target="_blank" rel="noreferrer">
                      Open live demo
                    </a>
                  )}
                </p>
              )}
            </article>
          </li>
        ))}
      </ul>
    </>
  );
}
