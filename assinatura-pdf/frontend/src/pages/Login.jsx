import { useState } from "react";
import { startAuthentication } from "@simplewebauthn/browser";
import { api, errorText, session } from "../api";
import { Alert, AuthShell, Field, Icon, paths } from "../ui.jsx";

export default function Login({ onLogin }) {
  const [form, setForm] = useState({ email: "", password: "" });
  const [challenge, setChallenge] = useState(null);
  const [code, setCode] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function run(fn) {
    setBusy(true); setError("");
    try { await fn(); } catch (err) { setError(errorText(err)); }
    setBusy(false);
  }

  const finish = async (body) => { session.set(body.access_token); await onLogin(); };

  const submitPassword = (e) => { e.preventDefault(); run(async () => {
    const body = await api("/auth/login", { method: "POST", json: form, auth: false });
    if (body.status === "totp_required") setChallenge(body.challenge); else await finish(body);
  }); };

  const submitCode = (e) => { e.preventDefault(); run(async () => {
    await finish(await api("/auth/login/totp", { method: "POST", json: { challenge, code }, auth: false }));
  }); };

  const passkey = () => run(async () => {
    const o = await api("/auth/passkey/options", { method: "POST", auth: false });
    const credential = await startAuthentication({ optionsJSON: o.options });
    await finish(await api("/auth/passkey/verify", {
      method: "POST", auth: false, json: { challenge_id: o.challenge_id, credential } }));
  });

  if (challenge) return (
    <AuthShell title="Verificação em duas etapas" subtitle="Digite o código do seu aplicativo autenticador ou um código de recuperação.">
      <form onSubmit={submitCode} className="space-y-4">
        <Field label="Código">
          <input className="input" value={code} onChange={(e) => setCode(e.target.value)} autoComplete="one-time-code" autoFocus required />
        </Field>
        <Alert>{error}</Alert>
        <button className="btn w-full" disabled={busy}>Confirmar</button>
      </form>
    </AuthShell>
  );

  return (
    <AuthShell title="Entrar" subtitle="Acesse sua conta para assinar documentos.">
      <form onSubmit={submitPassword} className="space-y-4">
        <Field label="E-mail"><input className="input" type="email" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} required /></Field>
        <Field label="Senha"><input className="input" type="password" value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} required /></Field>
        <Alert>{error}</Alert>
        <button className="btn w-full" disabled={busy}>Entrar</button>
      </form>
      <div className="my-5 flex items-center gap-3 text-xs text-slate-400"><span className="h-px flex-1 bg-slate-200" />ou<span className="h-px flex-1 bg-slate-200" /></div>
      <button className="btn-ghost w-full" onClick={passkey} disabled={busy}><Icon d={paths.shield} className="h-4 w-4" /> Entrar com passkey</button>
      <p className="mt-6 text-center text-sm text-slate-500">Ainda não tem conta? <a className="font-semibold text-emerald-700 hover:underline" href="#register">Cadastre-se</a></p>
    </AuthShell>
  );
}
