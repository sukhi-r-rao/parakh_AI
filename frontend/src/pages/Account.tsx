import { useMutation, useQueryClient } from "@tanstack/react-query";
import { LockKeyhole, Trash2 } from "lucide-react";
import { useState } from "react";
import { Link, useNavigate } from "react-router";
import { deleteAccount, maySignIn, useSession } from "../api/session";
import EmptyState from "../components/EmptyState";

/** `/account`: who is signed in, and deleting the account. */
export default function Account() {
  const session = useSession();
  const client = useQueryClient();
  const navigate = useNavigate();
  const [open, setOpen] = useState(false);
  const [password, setPassword] = useState("");
  const remove = useMutation({
    mutationFn: () => deleteAccount(password),
    onSuccess: () => {
      client.clear();
      navigate("/analyse");
    },
  });

  if (!session && !maySignIn())
    return (
      <div className="panel mx-auto mt-10 max-w-2xl">
        <EmptyState
          page
          icon={LockKeyhole}
          title="Sign in to manage your account"
          body="You can check files without an account."
        >
          <Link to="/login" className="abtn abtn-primary">
            Sign in
          </Link>
        </EmptyState>
      </div>
    );

  return (
    <div className="mx-auto max-w-2xl space-y-6">
      <h1 className="text-2xl font-semibold tracking-tight">Account</h1>

      <section className="panel p-6">
        <h2 className="text-base font-semibold">Signed in as</h2>
        <p className="mt-2 break-all text-ink2">{session?.email}</p>
      </section>

      <section className="panel p-6">
        <h2 className="text-base font-semibold">Delete account</h2>
        <p className="mt-2 text-sm text-ink2">
          This permanently removes your account, your saved results and any files still stored. It
          cannot be undone.
        </p>
        {!open ? (
          <button type="button" className="abtn abtn-danger mt-4" onClick={() => setOpen(true)}>
            <Trash2 size={16} strokeWidth={1.75} aria-hidden="true" />
            Delete my account
          </button>
        ) : (
          <form
            className="mt-4 grid gap-4"
            onSubmit={(event) => {
              event.preventDefault();
              remove.mutate();
            }}
          >
            <label className="block text-sm font-medium">
              Enter your password to confirm
              <input
                type="password"
                autoComplete="current-password"
                maxLength={128}
                value={password}
                onChange={(event) => setPassword(event.target.value)}
                className="field mt-2"
              />
            </label>
            {remove.error && (
              <p role="alert" className="rounded-xl bg-goldsoft p-3 text-sm text-ind">
                {remove.error.message}
              </p>
            )}
            <div className="flex flex-wrap gap-3">
              <button className="abtn abtn-danger" disabled={!password || remove.isPending}>
                {remove.isPending ? "Deleting…" : "Delete for good"}
              </button>
              <button type="button" className="abtn abtn-outline" onClick={() => setOpen(false)}>
                Keep my account
              </button>
            </div>
          </form>
        )}
      </section>
    </div>
  );
}
