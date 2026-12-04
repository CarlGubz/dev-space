"use client";

import { useState } from "react";
import { sendContact, ApiError } from "@/lib/api";

type State =
  | { kind: "idle" }
  | { kind: "sending" }
  | { kind: "sent"; detail: string }
  | { kind: "error"; detail: string };

export function ContactForm({ email }: { email: string }) {
  const [state, setState] = useState<State>({ kind: "idle" });

  async function onSubmit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = e.currentTarget;
    const data = new FormData(form);
    setState({ kind: "sending" });
    try {
      const res = await sendContact({
        name: String(data.get("name") ?? ""),
        email: String(data.get("email") ?? ""),
        message: String(data.get("message") ?? ""),
        website: String(data.get("website") ?? ""),
      });
      setState({ kind: "sent", detail: res.detail });
      form.reset();
    } catch (err) {
      setState({ kind: "error", detail: err instanceof ApiError ? err.message : "The message couldn't be sent." });
    }
  }

  return (
    <form className="contact" onSubmit={onSubmit} noValidate={false}>
      <div className="field">
        <label htmlFor="c-name">Your name</label>
        <input id="c-name" name="name" required maxLength={120} autoComplete="name" />
      </div>
      <div className="field">
        <label htmlFor="c-email">Email</label>
        <input id="c-email" name="email" type="email" required maxLength={254} autoComplete="email" />
      </div>
      <div className="field">
        <label htmlFor="c-message">Message</label>
        <textarea id="c-message" name="message" required minLength={10} maxLength={4000} rows={5} />
      </div>
      {/* Honeypot for bots; hidden from people and assistive tech. */}
      <div className="hp" aria-hidden="true">
        <label htmlFor="c-website">Website</label>
        <input id="c-website" name="website" tabIndex={-1} autoComplete="off" />
      </div>
      <div className="contact__foot">
        <button className="btn btn--ink" type="submit" disabled={state.kind === "sending"}>
          {state.kind === "sending" ? "Sending…" : "Send message"}
        </button>
        <p className="contact__status" role="status">
          {state.kind === "sent" && state.detail}
          {state.kind === "error" && (
            <>
              {state.detail} Email <a href={`mailto:${email}`}>{email}</a> instead.
            </>
          )}
        </p>
      </div>
    </form>
  );
}
