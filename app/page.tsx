import { AskPanel } from "@/components/AskPanel";
import { ContactForm } from "@/components/ContactForm";
import { WorkGrid } from "@/components/WorkGrid";
import { portfolio, withBase } from "@/lib/content";

const { profile, capabilities, certifications, projects } = portfolio;

// Featured projects first, then newest; stable within a year.
const orderedProjects = [...projects].sort(
  (a, b) => Number(b.featured) - Number(a.featured) || b.year - a.year,
);

const buildDate = new Date().toISOString().slice(0, 10);

export default function Home() {
  return (
    <>
      <header className="masthead">
        <a className="masthead__name" href="#main">
          {profile.name}
        </a>
        <nav aria-label="Sections">
          <ul className="masthead__nav">
            <li><a href="#work">Work</a></li>
            <li><a href="#capabilities">Capabilities</a></li>
            <li><a href="#contact">Contact</a></li>
          </ul>
        </nav>
      </header>

      <main id="main">
        <section className="hero">
          <div className="hero__intro">
            <h1 className="hero__name">{profile.name}</h1>
            <p className="hero__role">{profile.role}</p>
            <p className="hero__lede">{profile.summary}</p>
            <dl className="hero__facts">
              <div>
                <dt>Experience</dt>
                <dd>{profile.yearsExperience} years</dd>
              </div>
              <div>
                <dt>Based in</dt>
                <dd>{profile.location}</dd>
              </div>
              <div>
                <dt>Status</dt>
                <dd>{profile.availability}</dd>
              </div>
            </dl>
          </div>
          <AskPanel />
        </section>

        <section id="work" className="section" aria-labelledby="work-h">
          <div className="section__head">
            <h2 id="work-h" className="section__title">Selected work</h2>
            <p className="section__intro">
              Products, rebuilds and learning projects — from AI pipelines to engineering software running in a browser.
            </p>
          </div>
          <WorkGrid projects={orderedProjects} />
        </section>

        <section id="capabilities" className="section" aria-labelledby="cap-h">
          <div className="section__head">
            <h2 id="cap-h" className="section__title">What I work on</h2>
            <p className="section__intro">{profile.longSummary}</p>
          </div>
          <div className="caps">
            {capabilities.map((c) => (
              <div key={c.id} className="cap">
                <h3 className="cap__title">{c.title}</h3>
                <p className="cap__body">{c.body}</p>
                <ul className="cap__items">
                  {c.items.map((i) => (
                    <li key={i}>{i}</li>
                  ))}
                </ul>
              </div>
            ))}
          </div>
          {/* {certifications.length > 0 && (
            <ul className="certs">
              {certifications.map((c) => (
                <li key={c.name}>
                  {c.name} <span className="certs__status">{c.status}</span>
                </li>
              ))}
            </ul>
          )} */}
        </section>

        <section id="contact" className="section section--contact" aria-labelledby="contact-h">
          <div className="section__head">
            <h2 id="contact-h" className="section__title">Get in touch</h2>
            <p className="section__intro">
              Hiring for an AI engineering role, or want to talk about one of these projects? Send a note and I&apos;ll
              reply by email.
            </p>
            <ul className="links">
              <li>
                <a href={`mailto:${profile.email}`}>{profile.email}</a>
              </li>
              {profile.links.map((l) => (
                <li key={l.url}>
                  <a href={withBase(l.url)} target="_blank" rel="noreferrer">
                    {l.label}
                  </a>
                </li>
              ))}
            </ul>
          </div>
          <ContactForm email={profile.email} />
        </section>
      </main>

      <footer className="titleblock" aria-label="Site details">
        <dl>
          <div className="tb tb--title">
            <dt>Title</dt>
            <dd>Portfolio of {profile.name}, {profile.role}</dd>
          </div>
          <div className="tb">
            <dt>Drawn by</dt>
            <dd>{profile.handle}</dd>
          </div>
          <div className="tb">
            <dt>Built with</dt>
            <dd>Next.js + FastAPI</dd>
          </div>
          <div className="tb">
            <dt>Revision</dt>
            <dd className="mono">{buildDate}</dd>
          </div>
          <div className="tb">
            <dt>API</dt>
            <dd className="mono">/api/py/docs</dd>
          </div>
          <div className="tb">
            <dt>Sheet</dt>
            <dd>1 of 1</dd>
          </div>
        </dl>
      </footer>
    </>
  );
}
