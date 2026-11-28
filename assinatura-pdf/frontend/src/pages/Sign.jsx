import { useEffect, useRef, useState } from "react";
import { api, errorText } from "../api";
import { Alert, Dropzone, Icon, paths, Spinner } from "../ui.jsx";
import PdfPage, { loadPdf, PageNav } from "../components/PdfPage.jsx";
import { formatBytes, validatePdf } from "../pdfUtil.js";

const BOX_W = 330, BOX_H = 95; // tamanho do selo em pontos (igual ao do servidor)
const clamp = (v, min, max) => Math.min(Math.max(v, min), Math.max(min, max));

function useWidth() {
  const ref = useRef(null);
  const [w, setW] = useState(640);
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const ro = new ResizeObserver(([e]) => setW(Math.max(280, Math.min(760, Math.floor(e.contentRect.width)))));
    ro.observe(el);
    return () => ro.disconnect();
  }, []);
  return [ref, w];
}

function Stepper({ step }) {
  const items = ["Escolher o PDF", "Posicionar o selo", "Baixar assinado"];
  return (
    <ol className="mb-6 flex items-center gap-2 text-sm">
      {items.map((t, i) => {
        const n = i + 1, done = step > n, on = step === n;
        return (
          <li key={t} className="flex items-center gap-2">
            <span className={`flex h-7 w-7 items-center justify-center rounded-full text-xs font-bold ${done ? "bg-emerald-600 text-white" : on ? "bg-emerald-700 text-white ring-4 ring-emerald-200" : "bg-slate-200 text-slate-500"}`}>
              {done ? <Icon d={paths.check} className="h-4 w-4" /> : n}
            </span>
            <span className={`hidden sm:inline ${on ? "font-semibold" : "text-slate-500"}`}>{t}</span>
            {n < 3 && <span className="mx-1 h-px w-6 bg-slate-300" />}
          </li>
        );
      })}
    </ol>
  );
}

// O selo arrastável. Clicar na página centraliza o selo no ponto clicado; arrastar o move.
function StampOverlay({ size, pos, setPos, name }) {
  const dragging = useRef(false);
  const { ptW, ptH, scale } = size;

  const place = (e) => {
    const r = e.currentTarget.getBoundingClientRect();
    const px = (e.clientX - r.left) / scale, py = (e.clientY - r.top) / scale;
    setPos({
      x: Math.round(clamp(px - BOX_W / 2, 0, ptW - BOX_W)),
      y: Math.round(clamp(ptH - py - BOX_H / 2, 0, ptH - BOX_H)),
    });
  };
  const now = new Date().toISOString().slice(0, 19).replace("T", " ");

  return (
    <div className="absolute inset-0 cursor-crosshair touch-none"
         onPointerDown={(e) => { e.currentTarget.setPointerCapture(e.pointerId); dragging.current = true; place(e); }}
         onPointerMove={(e) => dragging.current && place(e)}
         onPointerUp={() => { dragging.current = false; }}>
      <div className="pointer-events-none absolute overflow-hidden rounded-sm border-2 border-emerald-600 bg-emerald-50/90 p-[1.2%] font-mono leading-snug text-emerald-950 shadow-lg"
           style={{ left: pos.x * scale, top: (ptH - pos.y - BOX_H) * scale, width: BOX_W * scale, height: BOX_H * scale, fontSize: 9 * scale }}>
        <div className="truncate font-bold">Assinado digitalmente por: {name}</div>
        <div>Data (UTC): {now}</div>
        <div>ID: gerado ao assinar</div>
        <div>SHA-256 do original: …</div>
      </div>
    </div>
  );
}

function Workspace({ file, pdf, user, onDone, onReset }) {
  const [wrap, width] = useWidth();
  const [page, setPage] = useState(1);
  const [pos, setPos] = useState({ x: 50, y: 50 });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function sign() {
    setBusy(true); setError("");
    try {
      const form = new FormData();
      form.append("file", file); form.append("page", page);
      form.append("x", pos.x); form.append("y", pos.y);
      const r = await api("/documents/sign", { method: "POST", form });
      onDone({ blob: await r.blob(), id: r.headers.get("X-Signature-Id") });
    } catch (err) { setError(errorText(err)); setBusy(false); }
  }

  return (
    <div className="grid gap-6 lg:grid-cols-[1fr_320px]">
      <div ref={wrap} className="min-w-0 space-y-4 rounded-2xl bg-slate-200/60 p-4 sm:p-6">
        <PageNav page={page} total={pdf.numPages} onChange={setPage} />
        <PdfPage pdf={pdf} pageNumber={page} width={width}>
          {(size) => <StampOverlay size={size} pos={pos} setPos={setPos} name={user.name} />}
        </PdfPage>
        <p className="flex items-center justify-center gap-1.5 text-xs text-slate-600">
          <Icon d={paths.move} className="h-4 w-4" /> Clique ou arraste sobre a página para posicionar o selo
        </p>
      </div>

      <aside className="space-y-4 lg:sticky lg:top-4 lg:self-start">
        <div className="card space-y-3">
          <div className="flex items-start gap-3">
            <span className="rounded-xl bg-emerald-100 p-2 text-emerald-700"><Icon d={paths.file} /></span>
            <div className="min-w-0">
              <p className="truncate text-sm font-semibold">{file.name}</p>
              <p className="text-xs text-slate-500">{formatBytes(file.size)} · {pdf.numPages} {pdf.numPages === 1 ? "página" : "páginas"}</p>
            </div>
          </div>
          <dl className="grid grid-cols-3 gap-2 rounded-xl bg-slate-50 p-3 text-center text-xs">
            <div><dt className="text-slate-500">Página</dt><dd className="text-base font-bold">{page}</dd></div>
            <div><dt className="text-slate-500">X (pt)</dt><dd className="text-base font-bold">{pos.x}</dd></div>
            <div><dt className="text-slate-500">Y (pt)</dt><dd className="text-base font-bold">{pos.y}</dd></div>
          </dl>
          <p className="text-xs text-slate-500">Assinante: <strong>{user.name}</strong>. A data e o hash entram no selo na hora da assinatura.</p>
          <Alert>{error}</Alert>
          <button className="btn w-full" onClick={sign} disabled={busy}>
            {busy ? <><Spinner className="h-4 w-4" /> Assinando…</> : <><Icon d={paths.pen} className="h-4 w-4" /> Assinar nesta posição</>}
          </button>
          <button className="btn-ghost w-full" onClick={onReset} disabled={busy}>Trocar de arquivo</button>
        </div>
      </aside>
    </div>
  );
}

function Result({ result, onReset }) {
  const [pdf, setPdf] = useState(null);
  const [url] = useState(() => URL.createObjectURL(result.blob));
  const [wrap, width] = useWidth();
  useEffect(() => { loadPdf(result.blob).then(setPdf).catch(() => {}); return () => URL.revokeObjectURL(url); }, [result, url]);
  const [page, setPage] = useState(1);

  return (
    <div className="grid gap-6 lg:grid-cols-[1fr_320px]">
      <div ref={wrap} className="min-w-0 space-y-4 rounded-2xl bg-slate-200/60 p-4 sm:p-6">
        {pdf ? (<>
          <PageNav page={page} total={pdf.numPages} onChange={setPage} />
          <PdfPage pdf={pdf} pageNumber={page} width={width} />
        </>) : <div className="flex justify-center py-20 text-emerald-700"><Spinner className="h-8 w-8" /></div>}
      </div>
      <aside className="space-y-4 lg:sticky lg:top-4 lg:self-start">
        <div className="card space-y-4">
          <div className="flex items-center gap-3">
            <span className="rounded-full bg-emerald-100 p-2 text-emerald-700"><Icon d={paths.check} className="h-6 w-6" /></span>
            <div><p className="font-bold">Documento assinado</p><p className="text-xs text-slate-500">Veja o selo no PDF ao lado.</p></div>
          </div>
          <div className="rounded-xl bg-slate-50 p-3 text-xs">
            <p className="text-slate-500">ID da assinatura</p>
            <p className="break-all font-mono">{result.id}</p>
          </div>
          <a className="btn w-full" href={url} download="assinado.pdf"><Icon d={paths.download} className="h-4 w-4" /> Baixar PDF assinado</a>
          <button className="btn-ghost w-full" onClick={onReset}>Assinar outro documento</button>
        </div>
      </aside>
    </div>
  );
}

export default function Sign({ user }) {
  const [file, setFile] = useState(null);
  const [pdf, setPdf] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState(null);

  async function choose(f) {
    setError(""); setPdf(null); setFile(null);
    const problem = await validatePdf(f);
    if (problem) { setError(problem); return; }
    setLoading(true);
    try { setPdf(await loadPdf(f)); setFile(f); }
    catch { setError("Não foi possível ler este PDF. Ele pode estar protegido por senha ou corrompido."); }
    setLoading(false);
  }
  const reset = () => { setFile(null); setPdf(null); setResult(null); setError(""); };
  const step = result ? 3 : pdf ? 2 : 1;

  return (
    <div>
      <h1 className="mb-1 text-2xl font-bold tracking-tight">Assinar um PDF</h1>
      <p className="mb-5 text-sm text-slate-500">A pré-visualização é feita no seu navegador. O arquivo só segue para o servidor quando você clica em assinar.</p>
      <Stepper step={step} />
      {result ? <Result result={result} onReset={reset} />
        : pdf && file ? <Workspace file={file} pdf={pdf} user={user} onDone={setResult} onReset={reset} />
        : (
          <div className="mx-auto max-w-2xl space-y-4">
            {loading ? <div className="card flex items-center justify-center gap-3 py-14 text-emerald-700"><Spinner className="h-6 w-6" /> Lendo o documento…</div>
              : <Dropzone onFile={choose} />}
            <Alert>{error}</Alert>
          </div>
        )}
    </div>
  );
}
