"use client";

import { useCallback, useEffect, useState, type FormEvent, type ReactNode } from "react";

import { PlanBadge, StatusBadge } from "@/components/ui/badges";
import { Button } from "@/components/ui/button";
import { TextField } from "@/components/ui/text-field";
import { ApiError, api } from "@/lib/api-client";
import type { PlanName, Session, Stats, WeddingStatus } from "@/types/api";

type View =
  | { kind: "loading" }
  | { kind: "signed-out" }
  | { kind: "signed-in"; session: Session }
  | { kind: "unreachable" };

const STATUSES: WeddingStatus[] = ["draft", "published", "archived"];
const PLANS: PlanName[] = ["normal", "pro"];

// First screen of the admin app. It proves the frontend can reach the API,
// sign in and read data. The real dashboard replaces it later.
export default function AdminPage() {
  const [view, setView] = useState<View>({ kind: "loading" });

  useEffect(() => {
    api
      .session()
      .then((session) => setView({ kind: "signed-in", session }))
      .catch((error: unknown) => {
        const unreachable = error instanceof ApiError && (error.status === 0 || error.status >= 500);
        setView({ kind: unreachable ? "unreachable" : "signed-out" });
      });
  }, []);

  return (
    <main className="mx-auto w-full max-w-xl px-4 py-12">
      <h1 className="text-2xl font-semibold">Wedding invitations</h1>
      <div className="mt-8">
        {view.kind === "loading" && <p className="text-muted">Loading…</p>}
        {view.kind === "unreachable" && <Unreachable />}
        {view.kind === "signed-out" && (
          <SignInForm onSignedIn={(session) => setView({ kind: "signed-in", session })} />
        )}
        {view.kind === "signed-in" && (
          <Overview session={view.session} onSignedOut={() => setView({ kind: "signed-out" })} />
        )}
      </div>
    </main>
  );
}

function Unreachable() {
  return (
    <div role="alert" className="rounded-lg border border-danger bg-danger-soft p-4">
      <p className="font-medium text-danger">Can't reach the API.</p>
      <p className="mt-1 text-sm">
        Start the backend with <code>uvicorn app.main:app --port 8000</code> in the backend folder, then reload this
        page.
      </p>
    </div>
  );
}

function SignInForm({ onSignedIn }: { onSignedIn: (session: Session) => void }) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      onSignedIn(await api.login(email, password));
    } catch (failure) {
      setError(failure instanceof ApiError ? failure.message : "Something went wrong. Try again.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-5 rounded-lg border border-line bg-surface p-6">
      <h2 className="text-lg font-medium">Sign in</h2>
      <TextField
        label="Email"
        type="email"
        autoComplete="username"
        required
        value={email}
        onChange={(event) => setEmail(event.target.value)}
      />
      <TextField
        label="Password"
        type="password"
        autoComplete="current-password"
        required
        value={password}
        onChange={(event) => setPassword(event.target.value)}
      />
      {error ? (
        <p role="alert" className="text-sm text-danger">
          {error}
        </p>
      ) : null}
      <Button type="submit" loading={submitting}>
        {submitting ? "Signing in…" : "Sign in"}
      </Button>
    </form>
  );
}

function Overview({ session, onSignedOut }: { session: Session; onSignedOut: () => void }) {
  const [stats, setStats] = useState<Stats | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(() => {
    setError(null);
    api
      .stats()
      .then(setStats)
      .catch((failure: unknown) => {
        if (failure instanceof ApiError && failure.status === 401) {
          onSignedOut();
          return;
        }
        setError(failure instanceof ApiError ? failure.message : "Something went wrong. Try again.");
      });
  }, [onSignedOut]);

  useEffect(load, [load]);

  async function signOut() {
    await api.logout().catch(() => undefined);
    onSignedOut();
  }

  return (
    <section className="space-y-6">
      <div className="flex items-center justify-between gap-4">
        <p>
          Signed in as <strong className="font-medium">{session.user.name}</strong>
        </p>
        <Button variant="secondary" onClick={signOut}>
          Sign out
        </Button>
      </div>

      {error ? (
        <div role="alert" className="space-y-3">
          <p className="text-sm text-danger">{error}</p>
          <Button variant="secondary" onClick={load}>
            Try again
          </Button>
        </div>
      ) : null}

      {stats ? (
        <dl className="divide-y divide-line rounded-lg border border-line bg-surface">
          <Row label="All invitations" value={stats.total} />
          {STATUSES.map((status) => (
            <Row key={status} label={<StatusBadge status={status} />} value={stats.by_status[status]} />
          ))}
          {PLANS.map((plan) => (
            <Row key={plan} label={<PlanBadge plan={plan} />} value={stats.by_plan[plan]} />
          ))}
        </dl>
      ) : null}
    </section>
  );
}

function Row({ label, value }: { label: ReactNode; value: number }) {
  return (
    <div className="flex items-center justify-between px-4 py-3">
      <dt>{label}</dt>
      <dd className="text-lg font-medium tabular-nums">{value}</dd>
    </div>
  );
}
