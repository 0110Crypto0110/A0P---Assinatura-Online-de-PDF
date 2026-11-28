import { useEffect, useState } from "react";
import { api, refresh, session } from "./api";
import { Logo, Spinner } from "./ui.jsx";
import Login from "./pages/Login.jsx";
import Register from "./pages/Register.jsx";
import Sign from "./pages/Sign.jsx";
import Verify from "./pages/Verify.jsx";
import Security from "./pages/Security.jsx";

export default function App() {
  const [user, setUser] = useState(null);
  const [ready, setReady] = useState(false);
  const [route, setRoute] = useState(location.hash.slice(1) || "verify");

  useEffect(() => {
    const onHash = () => setRoute(location.hash.slice(1) || "verify");
    addEventListener("hashchange", onHash);
    return () => removeEventListener("hashchange", onHash);
  }, []);

  useEffect(() => { // restaura a sessão pelo cookie de refresh
    (async () => {
      try { await refresh(); setUser(await api("/me")); } catch { /* sem sessão */ }
      setReady(true);
    })();
  }, []);

  useEffect(() => session.subscribe((has) => { if (!has) setUser(null); }), []);

  const go = (r) => { location.hash = r; };
  const onLogin = async () => { setUser(await api("/me")); go("sign"); };
  const logout = async () => {
    try { await api("/auth/logout", { method: "POST" }); } catch { /* já encerrada */ }
    session.set(null); go("login");
  };

  if (!ready) return <div className="flex min-h-screen items-center justify-center text-emerald-700"><Spinner className="h-8 w-8" /></div>;

  let page;
  if (route === "verify") page = <Verify />;
  else if (!user && route === "register") page = <Register onDone={() => go("login")} />;
  else if (!user) page = <Login onLogin={onLogin} />;
  else if (route === "security") page = <Security user={user} onUser={setUser} onLoggedOutEverywhere={() => { session.set(null); go("login"); }} />;
  else page = <Sign user={user} />;

  const Nav = ({ to, children }) => (
    <a href={`#${to}`} className={`rounded-full px-3.5 py-1.5 text-sm font-medium transition ${route === to ? "bg-emerald-700 text-white" : "text-slate-600 hover:bg-slate-100"}`}>{children}</a>
  );

  return (
    <div className="mx-auto flex min-h-screen max-w-6xl flex-col px-4">
      <header className="flex flex-wrap items-center justify-between gap-3 py-5">
        <a href="#verify"><Logo /></a>
        <nav className="flex flex-wrap items-center gap-1">
          <Nav to="verify">Verificar</Nav>
          {user ? (<>
            <Nav to="sign">Assinar</Nav>
            <Nav to="security">Segurança</Nav>
            <button className="rounded-full px-3.5 py-1.5 text-sm font-medium text-slate-600 hover:bg-slate-100" onClick={logout}>Sair</button>
          </>) : (<>
            <Nav to="login">Entrar</Nav>
            <Nav to="register">Cadastrar</Nav>
          </>)}
        </nav>
      </header>
      <main className="flex-1 pb-12 pt-2">{page}</main>
      <footer className="border-t border-slate-200 py-5 text-center text-xs text-slate-500">
        Seus PDFs são processados em memória e não ficam guardados no servidor.
      </footer>
    </div>
  );
}
