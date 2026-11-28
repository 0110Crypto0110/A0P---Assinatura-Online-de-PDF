import { useEffect, useRef, useState } from "react";
import * as pdfjs from "pdfjs-dist";
import workerSrc from "pdfjs-dist/build/pdf.worker.min.js?url";
import { Icon, paths, Spinner } from "../ui.jsx";

pdfjs.GlobalWorkerOptions.workerSrc = workerSrc;

// Aceita File ou Blob. O pdf.js roda num worker e não envia o arquivo a lugar nenhum.
export async function loadPdf(blob) {
  return pdfjs.getDocument({ data: new Uint8Array(await blob.arrayBuffer()) }).promise;
}

// Desenha uma página na largura pedida. `children(size)` desenha por cima, e size traz
// o tamanho real da página em pontos (ptW, ptH) e a escala (pixels por ponto).
export default function PdfPage({ pdf, pageNumber, width, children }) {
  const canvas = useRef(null);
  const [size, setSize] = useState(null);

  useEffect(() => {
    let task;
    let dead = false;
    (async () => {
      const page = await pdf.getPage(pageNumber);
      const base = page.getViewport({ scale: 1 });
      const scale = width / base.width;
      const dpr = window.devicePixelRatio || 1;
      const viewport = page.getViewport({ scale: scale * dpr });
      const el = canvas.current;
      if (!el || dead) return;
      el.width = viewport.width;
      el.height = viewport.height;
      el.style.width = `${width}px`;
      el.style.height = `${base.height * scale}px`;
      task = page.render({ canvasContext: el.getContext("2d"), viewport });
      try { await task.promise; } catch { return; } // cancelado ao trocar de página
      if (!dead) setSize({ ptW: base.width, ptH: base.height, scale });
    })();
    return () => { dead = true; task?.cancel(); };
  }, [pdf, pageNumber, width]);

  return (
    <div className="relative mx-auto bg-white shadow-lg ring-1 ring-slate-300/60" style={{ width }}>
      <canvas ref={canvas} className="block" style={{ width, height: width * 1.414 }} />
      {!size && <div className="absolute inset-0 flex items-center justify-center text-emerald-700"><Spinner className="h-8 w-8" /></div>}
      {size && children?.(size)}
    </div>
  );
}

export function PageNav({ page, total, onChange }) {
  return (
    <div className="flex items-center justify-center gap-3 text-sm">
      <button type="button" className="btn-ghost !px-2.5" disabled={page <= 1} onClick={() => onChange(page - 1)} aria-label="Página anterior"><Icon d={paths.left} className="h-4 w-4" /></button>
      <span className="min-w-24 text-center font-medium">Página {page} de {total}</span>
      <button type="button" className="btn-ghost !px-2.5" disabled={page >= total} onClick={() => onChange(page + 1)} aria-label="Próxima página"><Icon d={paths.right} className="h-4 w-4" /></button>
    </div>
  );
}
