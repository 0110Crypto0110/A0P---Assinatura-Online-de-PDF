import { useState } from "react";
import { api, errorText } from "../api";
import { Alert, AuthShell, Field } from "../ui.jsx";

export default function Register({ onDone }) {
  const [form, setForm] = useState({ name: "", email: "", password: "" });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value });

  async function submit(e) {
    e.preventDefault();
    setBusy(true); setError("");
    try { await api("/auth/register", { method: "POST", json: form, auth: false }); onDone(); }
    catch (err) { setError(errorText(err)); }
    setBusy(false);
  }

  return (
    <AuthShell title="Criar conta" subtitle="Leva menos de um minuto. Suas chaves de assinatura são geradas no cadastro.">
      <form onSubmit={submit} className="space-y-4">
        <Field label="Nome"><input className="input" value={form.name} onChange={set("name")} required /></Field>
        <Field label="E-mail"><input className="input" type="email" value={form.email} onChange={set("email")} required /></Field>
        <Field label="Senha">
          <input className="input" type="password" value={form.password} onChange={set("password")} required />
          <span className="text-xs text-slate-500">Mínimo de 12 caracteres, com maiúsculas, minúsculas, números e símbolos.</span>
        </Field>
        <Alert>{error}</Alert>
        <button className="btn w-full" disabled={busy}>Cadastrar</button>
      </form>
      <p className="mt-6 text-center text-sm text-slate-500">Já tem conta? <a className="font-semibold text-emerald-700 hover:underline" href="#login">Entrar</a></p>
    </AuthShell>
  );
}
