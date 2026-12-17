import type { ReactNode } from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AuthProvider, useAuth } from "./context/AuthContext";
import Login from "./pages/login/login";
import Problems from "./pages/problems/problems";

function RequireAuth({ children }: { children: ReactNode }) {
  const { user, loading, error } = useAuth();
  if (loading) return <main role="status">Checking your session…</main>;
  if (error) return <main role="alert">{error}</main>;
  if (!user) return <Navigate to="/login" replace />;
  return children;
}

function LoginRoute() {
  const { user, loading, error } = useAuth();
  if (loading) return <main role="status">Checking your session…</main>;
  if (error) return <main role="alert">{error}</main>;
  return user ? <Navigate to="/problems" replace /> : <Login />;
}

function HomeRoute() {
  const { user, loading, error } = useAuth();
  if (loading) return <main role="status">Checking your session…</main>;
  if (error) return <main role="alert">{error}</main>;
  return <Navigate to={user ? "/problems" : "/login"} replace />;
}

function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <Routes>
          <Route path="/" element={<HomeRoute />} />
          <Route path="/login" element={<LoginRoute />} />
          <Route path="/problems" element={<RequireAuth><Problems /></RequireAuth>} />
          <Route path="*" element={<Navigate to="/problems" replace />} />
        </Routes>
      </AuthProvider>
    </BrowserRouter>
  );
}

export default App;
