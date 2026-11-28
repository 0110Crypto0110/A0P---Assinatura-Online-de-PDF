const MAX = 20 * 1024 * 1024; // mesmo limite do servidor (REQ-61)

export function formatBytes(n) {
  return n < 1024 * 1024 ? `${(n / 1024).toFixed(0)} KB` : `${(n / 1024 / 1024).toFixed(1)} MB`;
}

// Conferência prévia, só para dar resposta rápida. A validação que vale é a do servidor.
export async function validatePdf(file) {
  if (file.size > MAX) return "O arquivo passa do limite de 20 MB.";
  const head = new TextDecoder().decode(await file.slice(0, 5).arrayBuffer());
  if (head !== "%PDF-") return "Este arquivo não parece ser um PDF.";
  return "";
}
