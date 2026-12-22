import { lazy, Suspense } from "react";
import { Route, Routes } from "react-router";
import AppShell from "./components/AppShell";
import ErrorBoundary from "./components/ErrorBoundary";
import Layout from "./components/Layout";
import Account from "./pages/Account";
import Admin from "./pages/Admin";
import Analyse from "./pages/Analyse";
import Auth from "./pages/Auth";
import History from "./pages/History";
import Placeholder from "./pages/Placeholder";
import Progress from "./pages/Progress";
import Results from "./pages/Results";

const Landing = lazy(() => import("./pages/Landing"));
const About = lazy(() => import("./pages/About"));
const Privacy = lazy(() => import("./pages/Privacy"));

/** Routes from frontend specification section 9. */

const later = (page: React.ReactNode) => (
  <Suspense fallback={<div className="skeleton h-64" />}>{page}</Suspense>
);

export default function App() {
  return (
    <ErrorBoundary>
      <Routes>
        <Route element={<AppShell />}>
          <Route path="/analyse" element={<Analyse />} />
          <Route path="/jobs/:id" element={<Progress />} />
          <Route path="/results/:id" element={<Results />} />
          <Route path="/account" element={<Account />} />
          <Route path="/admin" element={<Admin />} />
          <Route path="/history" element={<History />} />
        </Route>
        <Route path="/login" element={<Auth key="login" mode="login" />} />
        <Route path="/register" element={<Auth key="register" mode="register" />} />
        <Route element={<Layout />}>
          <Route path="/" element={later(<Landing />)} />
          <Route path="/about" element={later(<About />)} />
          <Route path="/privacy" element={later(<Privacy />)} />
          <Route path="*" element={<Placeholder title="Page not found" missing />} />
        </Route>
      </Routes>
    </ErrorBoundary>
  );
}
