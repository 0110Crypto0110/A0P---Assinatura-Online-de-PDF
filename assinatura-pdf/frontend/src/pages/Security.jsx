import { useCallback, useEffect, useState } from "react";
import { QRCodeSVG } from "qrcode.react";
import { startRegistration } from "@simplewebauthn/browser";
import { api, errorText } from "../api";
import { Alert, Field } from "../ui.jsx";

const LABEL = {
  login_new_ip: "Login a partir de um IP novo", "2fa_enable": "2FA ativado",
  "2fa_disable": "2FA desativado", password_change: "Senha alterada",
  totp_alert: "Vários códigos de 2FA inválidos", ip_mismatch: "Token usado de outro IP",
  refresh_reuse: "Sessão renovada duas vezes: todas foram encerradas",
};

function useAction() {
  const [msg, setMsg] = useState({ kind: "error", text: "" });
  const run = async (fn, okText) => {
    try { await fn(); setMsg({ kind: "ok", text: okText || "" }); }
    catch (e) { setMsg({ kind: "error", text: errorText(e) }); }
  };
  return [msg, run];
}

function Activity() {
  const [items, setItems] = useState([]);
  const load = useCallback(() => api("/security/activity").then(setItems), []);
  useEffect(() => { load(); }, [load]);
  const unseen = items.some((i) => i.new);
  return (
    <section className="card space-y-3">
      <h2 className="font-semibold">Atividade de segurança</h2>
      {unseen && <Alert kind="warn">Há eventos que você ainda não viu. Se algum não foi você, encerre as sessões e troque a senha.</Alert>}
      {!items.length && <p className="text-sm text-slate-500">Nenhum evento.</p>}
      <ul className="space-y-1 text-sm">
        {items.map((i) => (
          <li key={i.id} className={i.new ? "rounded bg-amber-100 px-2 py-1 font-medium" : "px-2 py-1"}>
            {LABEL[i.action] || i.action} · {new Date(i.ts).toLocaleString("pt-BR")} · {i.ip}
          </li>))}
      </ul>
      {unseen && <button className="btn-ghost" onClick={() => api("/security/activity/seen", { method: "POST" }).then(load)}>Marcar como vistos</button>}
    </section>
  );
}

function TwoFactor({ user, onUser }) {
  const [setup, setSetup] = useState(null);
  const [codes, setCodes] = useState(null);
  const [code, setCode] = useState("");
  const [password, setPassword] = useState("");
  const [msg, run] = useAction();
  const refreshUser = async () => onUser(await api("/me"));

  if (user.totp_enabled) return (
    <section className="card space-y-3">
      <h2 className="font-semibold">Verificação em duas etapas</h2>
      <p className="text-sm">Ativada. Para desativar, confirme a senha e um código.</p>
      <Field label="Senha"><input className="input" type="password" value={password} onChange={(e) => setPassword(e.target.value)} /></Field>
      <Field label="Código"><input className="input" value={code} onChange={(e) => setCode(e.target.value)} /></Field>
      <Alert kind={msg.kind}>{msg.text}</Alert>
      <button className="btn-ghost" onClick={() => run(async () => {
        await api("/2fa/disable", { method: "POST", json: { password, code } }); await refreshUser();
      }, "2FA desativado.")}>Desativar 2FA</button>
    </section>
  );

  return (
    <section className="card space-y-3">
      <h2 className="font-semibold">Verificação em duas etapas</h2>
      {codes ? (<>
        <Alert kind="warn">Guarde estes códigos de recuperação. Cada um vale uma vez e não será mostrado de novo.</Alert>
        <pre className="rounded bg-slate-100 p-3 text-sm">{codes.join("\n")}</pre>
        <button className="btn-ghost" onClick={() => { setCodes(null); setSetup(null); }}>Já guardei</button>
      </>) : setup ? (<>
        <p className="text-sm">Leia o QR Code no Google Authenticator, Authy ou similar e digite o código gerado.</p>
        <QRCodeSVG value={setup.otpauth_uri} size={168} />
        <p className="break-all text-xs text-slate-500">Chave manual: {setup.secret}</p>
        <Field label="Código de 6 dígitos"><input className="input" value={code} onChange={(e) => setCode(e.target.value)} inputMode="numeric" /></Field>
        <Alert kind={msg.kind}>{msg.text}</Alert>
        <button className="btn" onClick={() => run(async () => {
          const r = await api("/2fa/enable", { method: "POST", json: { code } });
          setCodes(r.recovery_codes); await refreshUser();
        })}>Ativar</button>
      </>) : (
        <button className="btn" onClick={() => run(async () => setSetup(await api("/2fa/setup", { method: "POST" })))}>Configurar 2FA</button>
      )}
    </section>
  );
}

function Passkeys() {
  const [items, setItems] = useState([]);
  const [name, setName] = useState("");
  const [msg, run] = useAction();
  const load = useCallback(() => api("/passkeys").then(setItems), []);
  useEffect(() => { load(); }, [load]);

  const add = () => run(async () => {
    const o = await api("/passkeys/register/options", { method: "POST" });
    const credential = await startRegistration({ optionsJSON: o.options });
    await api("/passkeys/register/verify", { method: "POST", json: { challenge_id: o.challenge_id, credential, name } });
    setName(""); await load();
  }, "Passkey registrada.");

  return (
    <section className="card space-y-3">
      <h2 className="font-semibold">Passkeys</h2>
      <ul className="space-y-1 text-sm">
        {items.map((p) => (
          <li key={p.id} className="flex items-center justify-between">
            <span>{p.name || "Sem nome"} · {new Date(p.created_at).toLocaleDateString("pt-BR")}</span>
            <button className="btn-ghost" onClick={() => run(async () => { await api(`/passkeys/${p.id}`, { method: "DELETE" }); await load(); })}>Revogar</button>
          </li>))}
        {!items.length && <li className="text-slate-500">Nenhum dispositivo.</li>}
      </ul>
      <div className="flex gap-2">
        <input className="input" placeholder="Nome do dispositivo" value={name} onChange={(e) => setName(e.target.value)} />
        <button className="btn whitespace-nowrap" onClick={add}>Adicionar</button>
      </div>
      <Alert kind={msg.kind}>{msg.text}</Alert>
    </section>
  );
}

function Sessions({ onLoggedOutEverywhere }) {
  const [items, setItems] = useState([]);
  const [msg, run] = useAction();
  const load = useCallback(() => api("/sessions").then(setItems), []);
  useEffect(() => { load(); }, [load]);
  return (
    <section className="card space-y-3">
      <h2 className="font-semibold">Sessões</h2>
      <ul className="space-y-2 text-sm">
        {items.map((s) => (
          <li key={s.id} className="flex items-center justify-between gap-2">
            <span className="min-w-0 truncate">{s.current ? "(esta) " : ""}{s.ip} · {new Date(s.created_at).toLocaleString("pt-BR")} · {s.user_agent}{s.revoked ? " · encerrada" : ""}</span>
            {!s.revoked && !s.current && <button className="btn-ghost" onClick={() => run(async () => { await api(`/sessions/${s.id}`, { method: "DELETE" }); await load(); })}>Encerrar</button>}
          </li>))}
      </ul>
      <Alert kind={msg.kind}>{msg.text}</Alert>
      <button className="btn-ghost" onClick={() => run(async () => { await api("/auth/logout-all", { method: "POST" }); onLoggedOutEverywhere(); })}>Sair de todos os dispositivos</button>
    </section>
  );
}

function Password({ onLoggedOutEverywhere }) {
  const [form, setForm] = useState({ current_password: "", new_password: "" });
  const [msg, run] = useAction();
  return (
    <section className="card space-y-3">
      <h2 className="font-semibold">Trocar senha</h2>
      <Field label="Senha atual"><input className="input" type="password" value={form.current_password} onChange={(e) => setForm({ ...form, current_password: e.target.value })} /></Field>
      <Field label="Nova senha"><input className="input" type="password" value={form.new_password} onChange={(e) => setForm({ ...form, new_password: e.target.value })} /></Field>
      <Alert kind={msg.kind}>{msg.text}</Alert>
      <button className="btn" onClick={() => run(async () => {
        await api("/auth/password", { method: "POST", json: form }); onLoggedOutEverywhere();
      })}>Trocar (encerra todas as sessões)</button>
    </section>
  );
}

export default function Security({ user, onUser, onLoggedOutEverywhere }) {
  return (
    <div className="mx-auto max-w-3xl space-y-4">
      <h1 className="text-2xl font-bold tracking-tight">Segurança da conta</h1>
      <Activity />
      <TwoFactor user={user} onUser={onUser} />
      <Passkeys />
      <Sessions onLoggedOutEverywhere={onLoggedOutEverywhere} />
      <Password onLoggedOutEverywhere={onLoggedOutEverywhere} />
    </div>
  );
}
