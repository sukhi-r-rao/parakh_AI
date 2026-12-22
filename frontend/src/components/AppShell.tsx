import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ChevronsUpDown,
  History as HistoryIcon,
  Info,
  LogOut,
  Menu,
  Moon,
  Plus,
  Search,
  ShieldCheck,
  Sun,
  UserRound,
  X,
} from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { Helmet } from "react-helmet-async";
import { Link, NavLink, Outlet, useLocation } from "react-router";
import { getHistory } from "../api/client";
import { signOut, useSession } from "../api/session";
import { dayGroup, dotFor, kindOf } from "../lib/kinds";
import { useRecent } from "../lib/recent";
import { useTheme } from "../lib/theme";
import ErrorBoundary from "./ErrorBoundary";
import Logo from "./Logo";
import SystemStatus from "./SystemStatus";

const TITLES: [RegExp, string][] = [
  [/^\/analyse/, "New check"],
  [/^\/jobs\//, "Checking your file"],
  [/^\/results\//, "Result"],
  [/^\/history/, "History"],
  [/^\/admin/, "Admin"],
  [/^\/account/, "Account"],
];

interface Row {
  id: string;
  name: string;
  modality: string;
  at: number;
  label: string | null;
}

/** The signed-in app: a left sidebar (new check, history, account) and the page beside it. */
export default function AppShell() {
  const { pathname } = useLocation();
  const client = useQueryClient();
  const { theme, toggle } = useTheme();
  const [open, setOpen] = useState(false);
  const title = TITLES.find(([pattern]) => pattern.test(pathname))?.[1] ?? "Parakh AI";

  useEffect(() => {
    window.scrollTo(0, 0);
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setOpen(false);
    // A new check or a deleted one changes the sidebar's list.
    void client.invalidateQueries({ queryKey: ["history"] });
  }, [pathname, client]);

  return (
    <div className="min-h-dvh lg:grid lg:grid-cols-[288px_minmax(0,1fr)]">
      <Helmet>
        <title>{`${title} · Parakh AI`}</title>
        <meta name="robots" content="noindex, nofollow" />
      </Helmet>
      <a className="skip-link" href="#content">
        Skip to content
      </a>

      {open && (
        <button
          aria-label="Close menu"
          className="fixed inset-0 z-30 bg-black/50 lg:hidden"
          style={{ animation: "fade-in 160ms" }}
          onClick={() => setOpen(false)}
        />
      )}
      <aside
        aria-label="Sidebar"
        className={`fixed inset-y-0 left-0 z-40 flex w-[288px] max-w-[86vw] flex-col border-r border-line bg-sunken lg:sticky lg:top-0 lg:z-0 lg:h-dvh lg:max-w-none ${open ? "" : "hidden lg:flex"}`}
        style={open ? { animation: "drawer-in 220ms var(--ease-out)" } : undefined}
      >
        <Sidebar onClose={() => setOpen(false)} theme={theme} onTheme={toggle} />
      </aside>

      <div className="flex min-h-dvh min-w-0 flex-col">
        <header className="sticky top-0 z-20 flex h-14 items-center gap-3 border-b border-line bg-bg/85 px-4 backdrop-blur md:px-8">
          <button
            type="button"
            className="abtn abtn-ghost -ml-2 size-10 !p-0 lg:hidden"
            aria-label="Open menu"
            onClick={() => setOpen(true)}
          >
            <Menu size={20} strokeWidth={1.75} />
          </button>
          <p className="text-sm font-semibold">{title}</p>
          <div className="ml-auto flex items-center gap-3">
            <span className="hidden sm:block">
              <SystemStatus />
            </span>
            <button
              type="button"
              onClick={toggle}
              aria-label={theme === "stone" ? "Switch to light theme" : "Switch to dark theme"}
              className="abtn abtn-ghost size-10 !p-0"
            >
              {theme === "stone" ? (
                <Sun size={18} strokeWidth={1.75} />
              ) : (
                <Moon size={18} strokeWidth={1.75} />
              )}
            </button>
          </div>
        </header>
        <main id="content" className="flex-1 px-4 py-8 md:px-8">
          <ErrorBoundary>
            <Outlet context={theme} />
          </ErrorBoundary>
        </main>
      </div>
    </div>
  );
}

function Sidebar({
  onClose,
  theme,
  onTheme,
}: {
  onClose: () => void;
  theme: string;
  onTheme: () => void;
}) {
  const session = useSession();
  const recent = useRecent();
  const { pathname } = useLocation();
  const [query, setQuery] = useState("");
  const history = useQuery({
    queryKey: ["history", session?.email, 1],
    queryFn: () => getHistory(1),
    enabled: session !== null,
    refetchInterval: 20_000,
  });

  const rows: Row[] = useMemo(() => {
    if (session)
      return (history.data?.items ?? []).map((item) => ({
        id: item.analysis_id,
        name:
          item.modality === "text" ? "Pasted text" : item.filename || kindOf(item.modality).label,
        modality: item.modality,
        at: +new Date(item.created_at),
        label: item.label ?? null,
      }));
    return recent.map((item) => ({ ...item, label: null }));
  }, [session, history.data, recent]);

  const shown = rows.filter((row) => row.name.toLowerCase().includes(query.trim().toLowerCase()));
  const groups = ["Today", "Yesterday", "Previous 7 days", "Earlier"]
    .map((name) => [name, shown.filter((row) => dayGroup(row.at) === name)] as const)
    .filter(([, list]) => list.length > 0);

  return (
    <>
      <div className="flex h-14 flex-none items-center justify-between px-4">
        <Link to="/" aria-label="Parakh AI home" onClick={onClose}>
          <Logo />
        </Link>
        <button
          type="button"
          className="abtn abtn-ghost size-9 !p-0 lg:hidden"
          aria-label="Close menu"
          onClick={onClose}
        >
          <X size={18} />
        </button>
      </div>

      <div className="flex-none space-y-1 px-3 pb-3">
        <Link to="/analyse" className="abtn abtn-primary w-full">
          <Plus size={18} strokeWidth={2} aria-hidden="true" />
          New check
        </Link>
        <nav aria-label="App" className="space-y-0.5 pt-3">
          <NavLink
            to="/history"
            className={({ isActive }) => `nav-item ${isActive ? "active" : ""}`}
          >
            <HistoryIcon size={17} strokeWidth={1.75} aria-hidden="true" />
            History
          </NavLink>
          {session?.role === "admin" && (
            <NavLink
              to="/admin"
              className={({ isActive }) => `nav-item ${isActive ? "active" : ""}`}
            >
              <ShieldCheck size={17} strokeWidth={1.75} aria-hidden="true" />
              Admin
            </NavLink>
          )}
          <Link to="/about" className="nav-item">
            <Info size={17} strokeWidth={1.75} aria-hidden="true" />
            How it works
          </Link>
        </nav>
      </div>

      <div className="relative flex-none px-3 pb-2">
        <Search
          size={15}
          className="pointer-events-none absolute left-6 top-1/2 -translate-y-1/2 text-ink3"
          aria-hidden="true"
        />
        <input
          type="search"
          value={query}
          onChange={(event) => setQuery(event.target.value)}
          placeholder="Search your checks"
          aria-label="Search your checks"
          className="field !min-h-9 !pl-9 !text-[13.5px]"
        />
      </div>

      <div className="scroll-thin min-h-0 flex-1 overflow-y-auto px-3 pb-3">
        {groups.length === 0 ? (
          <p className="px-3 py-6 text-[13px] leading-relaxed text-ink2">
            {rows.length === 0
              ? session
                ? "Your checks will appear here."
                : "Checks you make in this tab will appear here."
              : "No checks match."}
          </p>
        ) : (
          groups.map(([name, list]) => (
            <section key={name} aria-label={name} className="mt-3 first:mt-1">
              <h2 className="px-3 pb-1 text-[11px] font-semibold uppercase tracking-wider text-ink3">
                {name}
              </h2>
              <ul>
                {list.map((row) => {
                  const Icon = kindOf(row.modality).icon;
                  const here = pathname === `/results/${row.id}`;
                  return (
                    <li key={row.id}>
                      <Link
                        to={`/results/${row.id}`}
                        title={row.name}
                        className={`nav-item !min-h-9 !gap-2.5 !font-normal ${here ? "active" : ""}`}
                      >
                        <Icon
                          size={15}
                          strokeWidth={1.75}
                          className="flex-none"
                          aria-hidden="true"
                        />
                        <span className="min-w-0 flex-1 truncate">{row.name}</span>
                        {session && (
                          <span
                            className={`size-2 flex-none rounded-full ${dotFor(row.label as never)}`}
                            aria-hidden="true"
                          />
                        )}
                      </Link>
                    </li>
                  );
                })}
              </ul>
            </section>
          ))
        )}
      </div>

      <div className="flex-none border-t border-line p-3">
        {session ? (
          <Account theme={theme} onTheme={onTheme} />
        ) : (
          <div className="space-y-3">
            <p className="px-1 text-[13px] leading-relaxed text-ink2">
              Sign in to keep your checks and see them on any visit.
            </p>
            <div className="grid grid-cols-2 gap-2">
              <Link to="/login" className="abtn abtn-outline">
                Sign in
              </Link>
              <Link to="/register" className="abtn abtn-primary">
                Sign up
              </Link>
            </div>
          </div>
        )}
      </div>
    </>
  );
}

function Account({ theme, onTheme }: { theme: string; onTheme: () => void }) {
  const session = useSession()!;
  const client = useQueryClient();
  const [open, setOpen] = useState(false);
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!open) return;
    const away = (event: MouseEvent) => {
      if (!box.current?.contains(event.target as Node)) setOpen(false);
    };
    const escape = (event: KeyboardEvent) => event.key === "Escape" && setOpen(false);
    document.addEventListener("mousedown", away);
    document.addEventListener("keydown", escape);
    return () => {
      document.removeEventListener("mousedown", away);
      document.removeEventListener("keydown", escape);
    };
  }, [open]);

  return (
    <div ref={box} className="relative">
      {open && (
        <div
          role="menu"
          className="panel absolute inset-x-0 bottom-full mb-2 p-1.5"
          style={{ animation: "fade-in 120ms" }}
        >
          <Link to="/history" role="menuitem" className="nav-item" onClick={() => setOpen(false)}>
            <HistoryIcon size={16} strokeWidth={1.75} aria-hidden="true" />
            History
          </Link>
          <Link to="/account" role="menuitem" className="nav-item" onClick={() => setOpen(false)}>
            <UserRound size={16} strokeWidth={1.75} aria-hidden="true" />
            Account
          </Link>
          {session.role === "admin" && (
            <Link to="/admin" role="menuitem" className="nav-item" onClick={() => setOpen(false)}>
              <ShieldCheck size={16} strokeWidth={1.75} aria-hidden="true" />
              Admin
            </Link>
          )}
          <button type="button" role="menuitem" className="nav-item w-full" onClick={onTheme}>
            {theme === "stone" ? (
              <Sun size={16} strokeWidth={1.75} aria-hidden="true" />
            ) : (
              <Moon size={16} strokeWidth={1.75} aria-hidden="true" />
            )}
            {theme === "stone" ? "Light theme" : "Dark theme"}
          </button>
          <button
            type="button"
            role="menuitem"
            className="nav-item w-full"
            onClick={() => void signOut().then(() => (client.clear(), setOpen(false)))}
          >
            <LogOut size={16} strokeWidth={1.75} aria-hidden="true" />
            Sign out
          </button>
        </div>
      )}
      <button
        type="button"
        aria-haspopup="menu"
        aria-expanded={open}
        onClick={() => setOpen(!open)}
        className="nav-item w-full !min-h-12 !gap-3 !px-2"
      >
        <span className="grid size-8 flex-none place-items-center rounded-full bg-ink text-sm font-semibold uppercase text-bg">
          {session.email[0]}
        </span>
        <span className="min-w-0 flex-1 text-left">
          <span className="block truncate text-[13.5px] font-medium text-ink">{session.email}</span>
          <span className="block text-[12px] text-ink3">
            {session.role === "admin" ? "Administrator" : "Signed in"}
          </span>
        </span>
        <ChevronsUpDown size={15} className="flex-none text-ink3" aria-hidden="true" />
      </button>
    </div>
  );
}
