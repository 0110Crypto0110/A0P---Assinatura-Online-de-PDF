import { useEffect, useState } from "react";
import { api, errorText } from "../api";
import { Alert, Dropzone, Icon, paths, Spinner } from "../ui.jsx";
import PdfPage, { loadPdf } from "../components/PdfPage.jsx";
import { formatBytes, validatePdf } from "../pdfUtil.js";

const LOOK = {
  integro: { icon: paths.check, box: "border-emerald-200 bg-emerald-50", badge: "bg-emerald-600 text-white", title: "Documento íntegro", text: "A assinatura é válida e o arquivo não foi alterado depois de assinado." },
  adulterado: { icon: paths.alert, box: "border-red-200 bg-red-50", badge: "bg-red-600 text-white", title: "Documento adulterado", text: "Este arquivo não confere com a assinatura registrada. Não confie nele." },
  nao_encontrada: { icon: paths.question, box: "border-amber-200 bg-amber-50", badge: "bg-amber-500 text-white", title: "Assinatura não encontrada", text: "Este PDF não tem uma assinatura digital embutida." },
};

export default function Verify() {
  const [file, setFile] = useState(null);
  const [pdf, setPdf] = useState(null);
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => { setPdf(null); if (file) loadPdf(file).then(setPdf).catch(() => {}); }, [file]);

  async function choose(f) {
    setError(""); setResult(null); setFile(null);
    const problem = await validatePdf(f);
    if (problem) { setError(problem); return; }
    setFile(f); setBusy(true);
    try {
      const form = new FormData();
      form.append("file", f);
      setResult(await api("/verify", { method: "POST", form, auth: false }));
    } catch (err) { setError(errorText(err)); }
    setBusy(false);
  }

  const look = result && LOOK[result.result];

  return (
    <div className="mx-auto max-w-3xl">
      <div className="mb-8 text-center">
        <h1 className="text-3xl font-bold tracking-tight">Verifique a autenticidade de um documento</h1>
        <p className="mx-auto mt-2 max-w-xl text-slate-600">Envie o PDF assinado. Conferimos a assinatura digital e se o arquivo foi alterado. Não precisa de conta, e o arquivo não é guardado.</p>
      </div>

      {!file && <Dropzone onFile={choose} hint="Arraste o PDF assinado, até 20 MB" />}
      <div className="mt-4"><Alert>{error}</Alert></div>

      {file && (
        <div className="grid items-start gap-5 sm:grid-cols-[220px_1fr]">
          <div className="space-y-2">
            {pdf ? <PdfPage pdf={pdf} pageNumber={1} width={220} /> : <div className="flex h-72 items-center justify-center rounded-lg bg-slate-100 text-emerald-700"><Spinner className="h-6 w-6" /></div>}
            <p className="truncate text-center text-xs text-slate-500">{file.name} · {formatBytes(file.size)}</p>
          </div>
          <div className="space-y-4">
            {busy && <div className="card flex items-center gap-3 text-emerald-700"><Spinner /> Verificando a assinatura…</div>}
            {look && (
              <div className={`rounded-2xl border p-6 ${look.box}`}>
                <div className="flex items-center gap-3">
                  <span className={`flex h-12 w-12 items-center justify-center rounded-full ${look.badge}`}><Icon d={look.icon} className="h-6 w-6" /></span>
                  <h2 className="text-xl font-bold">{look.title}</h2>
                </div>
                <p className="mt-3 text-sm text-slate-700">{look.text}</p>
                {result.signer && (
                  <dl className="mt-4 space-y-1 rounded-xl bg-white/70 p-3 text-sm">
                    <div className="flex justify-between gap-3"><dt className="text-slate-500">Assinado por</dt><dd className="font-semibold">{result.signer}</dd></div>
                    <div className="flex justify-between gap-3"><dt className="text-slate-500">Data</dt><dd>{new Date(result.signed_at).toLocaleString("pt-BR")}</dd></div>
                    <div><dt className="text-slate-500">ID</dt><dd className="break-all font-mono text-xs">{result.signature_id}</dd></div>
                  </dl>
                )}
              </div>
            )}
            <button className="btn-ghost" onClick={() => { setFile(null); setResult(null); setError(""); }}>Verificar outro documento</button>
          </div>
        </div>
      )}
    </div>
  );
}
