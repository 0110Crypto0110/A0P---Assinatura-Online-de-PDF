import { useState } from "react";

export const paths = {
  check: "M5 13l4 4L19 7",
  alert: "M12 9v4m0 4h.01M10.3 3.9L2.4 18a2 2 0 001.7 3h15.8a2 2 0 001.7-3L13.7 3.9a2 2 0 00-3.4 0z",
  question: ["M12 22a10 10 0 100-20 10 10 0 000 20z", "M9.1 9a3 3 0 115.8 1c0 2-3 2-3 4m.1 3h.01"],
  upload: "M4 16v3a2 2 0 002 2h12a2 2 0 002-2v-3M12 3v13m0-13l-4 4m4-4l4 4",
  download: "M4 16v3a2 2 0 002 2h12a2 2 0 002-2v-3M12 4v12m0 0l-4-4m4 4l4-4",
  file: ["M14 3H7a2 2 0 00-2 2v14a2 2 0 002 2h10a2 2 0 002-2V8l-5-5z", "M14 3v5h5"],
  pen: ["M4 20h4L19 9a2.8 2.8 0 00-4-4L4 16v4z", "M13.5 6.5l4 4"],
  left: "M15 18l-6-6 6-6",
  right: "M9 6l6 6-6 6",
  shield: ["M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6l8-3z", "M8.5 12l2.5 2.5 5-5"],
  move: "M5 9l-3 3 3 3M9 5l3-3 3 3M15 19l-3 3-3-3M19 9l3 3-3 3M2 12h20M12 2v20",
};

export function Icon({ d, className = "h-5 w-5" }) {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8"
         strokeLinecap="round" strokeLinejoin="round" className={className} aria-hidden="true">
      {[].concat(d).map((x, i) => <path key={i} d={x} />)}
    </svg>
  );
}

export function Logo({ light = false }) {
  return (
    <span className="flex items-center gap-2.5">
      <span className={`flex h-9 w-9 items-center justify-center rounded-xl shadow-sm ${light ? "bg-white/15 text-white" : "bg-gradient-to-br from-emerald-700 to-teal-500 text-white"}`}>
        <Icon d={paths.shield} />
      </span>
      <span className={`text-base font-bold tracking-tight ${light ? "text-white" : "text-slate-900"}`}>AssinaPDF</span>
    </span>
  );
}

export function Spinner({ className = "h-5 w-5" }) {
  return <svg className={`${className} animate-spin`} viewBox="0 0 24 24" fill="none"><circle cx="12" cy="12" r="9" stroke="currentColor" strokeOpacity=".25" strokeWidth="3" /><path d="M21 12a9 9 0 00-9-9" stroke="currentColor" strokeWidth="3" strokeLinecap="round" /></svg>;
}

export function Alert({ kind = "error", children }) {
  if (!children) return null;
  const color = kind === "error" ? "border-red-200 bg-red-50 text-red-800"
    : kind === "ok" ? "border-emerald-200 bg-emerald-50 text-emerald-800"
    : "border-amber-200 bg-amber-50 text-amber-900";
  return <div role="alert" className={`rounded-xl border px-3.5 py-2.5 text-sm ${color}`}>{children}</div>;
}

export function Field({ label, children }) {
  return <label className="block space-y-1.5"><span className="text-sm font-medium text-slate-700">{label}</span>{children}</label>;
}

export function Dropzone({ onFile, hint = "PDF de até 20 MB" }) {
  const [over, setOver] = useState(false);
  const take = (f) => { if (f) onFile(f); };
  return (
    <label
      onDragOver={(e) => { e.preventDefault(); setOver(true); }}
      onDragLeave={() => setOver(false)}
      onDrop={(e) => { e.preventDefault(); setOver(false); take(e.dataTransfer.files[0]); }}
      className={`flex cursor-pointer flex-col items-center justify-center gap-3 rounded-2xl border-2 border-dashed px-6 py-14 text-center transition focus-within:ring-4 focus-within:ring-emerald-600/20 ${over ? "border-emerald-600 bg-emerald-50" : "border-slate-300 bg-white hover:border-emerald-500 hover:bg-emerald-50/40"}`}>
      <input type="file" accept="application/pdf,.pdf" className="sr-only" onChange={(e) => take(e.target.files[0])} />
      <span className="flex h-14 w-14 items-center justify-center rounded-2xl bg-emerald-100 text-emerald-700"><Icon d={paths.upload} className="h-7 w-7" /></span>
      <span className="text-base font-semibold">Arraste o PDF aqui ou clique para escolher</span>
      <span className="text-sm text-slate-500">{hint}</span>
    </label>
  );
}

export function AuthShell({ title, subtitle, children }) {
  const points = ["Assinatura digital embutida no próprio PDF", "Verificação pública, sem precisar de conta", "Login com passkey e verificação em duas etapas"];
  return (
    <div className="mx-auto grid max-w-4xl overflow-hidden rounded-3xl border border-slate-200 bg-white shadow-xl md:grid-cols-2">
      <div className="hidden bg-gradient-to-br from-emerald-800 via-emerald-700 to-teal-600 p-9 text-white md:flex md:flex-col md:justify-between">
        <Logo light />
        <div>
          <h2 className="text-2xl font-bold leading-snug">Assine documentos com segurança e prove que ninguém os alterou.</h2>
          <ul className="mt-6 space-y-3 text-sm text-emerald-50">
            {points.map((p) => <li key={p} className="flex items-start gap-2"><span className="mt-0.5 rounded-full bg-white/20 p-0.5"><Icon d={paths.check} className="h-3.5 w-3.5" /></span>{p}</li>)}
          </ul>
        </div>
        <p className="text-xs text-emerald-100/80">Seus PDFs não ficam guardados no servidor.</p>
      </div>
      <div className="p-8">
        <h1 className="text-xl font-bold tracking-tight">{title}</h1>
        <p className="mb-6 mt-1 text-sm text-slate-500">{subtitle}</p>
        {children}
      </div>
    </div>
  );
}
