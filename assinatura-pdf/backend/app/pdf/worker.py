"""Worker isolado: valida, assina e verifica PDFs. Lê o pedido da entrada padrão.

Protocolo: 4 bytes (tamanho do cabeçalho) + cabeçalho JSON + bytes do PDF.
Saída: PDF assinado (sign) ou JSON (verify). Erros: {"error": CODIGO} e saída 3.
Este módulo não importa nada de app.core, então não enxerga a configuração do servidor.
"""
import base64
import io
import json
import re
import struct
import sys
import zlib

JS_RE = re.compile(rb"/JS\b|/JavaScript\b")          # REQ-63
STREAM_RE = re.compile(rb"stream\r?\n(.*?)endstream", re.S)
BOX_W, BOX_H = 330, 95


def fail(code: str):
    sys.stdout.write(json.dumps({"error": code}))
    sys.stdout.flush()
    sys.exit(3)


def has_javascript(data: bytes) -> bool:
    """Procura /JS e /JavaScript fora dos streams e dentro dos streams comprimidos.

    Limitação: nomes ofuscados (/J#53) e filtros diferentes de Flate não são vistos.
    """
    if JS_RE.search(STREAM_RE.sub(b"", data)):
        return True
    for m in STREAM_RE.finditer(data):
        body = m.group(1)
        if body[:1] != b"x":  # cabeçalho zlib
            continue
        try:
            decoded = zlib.decompressobj().decompress(body, 20_000_000)
        except zlib.error:
            continue
        if JS_RE.search(decoded):
            return True
    return False


def _ascii(text: str) -> str:
    import unicodedata
    return unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode() or "?"


def sign(h: dict, pdf: bytes) -> bytes:
    from asn1crypto import keys, x509
    from pyhanko.pdf_utils.incremental_writer import IncrementalPdfFileWriter
    from pyhanko.sign import signers
    from pyhanko.sign.fields import SigFieldSpec
    from pyhanko.stamp import TextStampStyle
    from pyhanko_certvalidator.registry import SimpleCertificateStore

    try:
        writer = IncrementalPdfFileWriter(io.BytesIO(pdf))
    except Exception:
        fail("PDF_INVALID")
    try:
        if h["page"] > int(writer.root["/Pages"]["/Count"]):
            fail("PDF_PAGE")
    except (KeyError, TypeError, ValueError):
        pass

    signer = signers.SimpleSigner(
        signing_cert=x509.Certificate.load(base64.b64decode(h["cert_der"])),
        signing_key=keys.PrivateKeyInfo.load(base64.b64decode(h["key_der"])),
        cert_registry=SimpleCertificateStore(),
    )
    meta = signers.PdfSignatureMetadata(field_name="Signature1", md_algorithm="sha256",
                                        reason="Assinatura digital")
    style = TextStampStyle(
        stamp_text=("Assinado digitalmente por: %(who)s\nData (UTC): %(when)s\n"
                    "ID: %(sig_id)s\nSHA-256 do original:\n%(h1)s\n%(h2)s"),
        border_width=1)
    x, y = float(h["x"]), float(h["y"])
    spec = SigFieldSpec(sig_field_name="Signature1", on_page=int(h["page"]) - 1,
                        box=(x, y, x + BOX_W, y + BOX_H))  # REQ-49
    digest = h["doc_hash"]
    params = {"who": _ascii(h["name"]), "when": h["ts"], "sig_id": h["sig_id"],
              "h1": digest[:32], "h2": digest[32:]}      # REQ-47 (fonte padrão: sem acentos)
    out = io.BytesIO()
    try:
        signers.PdfSigner(meta, signer=signer, stamp_style=style, new_field_spec=spec).sign_pdf(
            writer, output=out, appearance_text_params=params)
    except Exception:
        fail("SIGN_FAILED")
    return out.getvalue()


def verify(pdf: bytes) -> dict:
    from pyhanko.pdf_utils.reader import PdfFileReader
    from pyhanko.sign.validation import validate_pdf_signature

    try:
        reader = PdfFileReader(io.BytesIO(pdf))
        sigs = list(reader.embedded_signatures)
    except Exception:
        fail("PDF_INVALID")
    if not sigs:
        return {"found": False}

    results = []
    for sig in sigs:  # REQ-50: confere a assinatura criptográfica, não o desenho do selo
        try:
            st = validate_pdf_signature(sig)
            entire = getattr(st.coverage, "name", "") == "ENTIRE_FILE"  # nada acrescentado depois
            results.append({"ok": bool(st.intact and st.valid and entire)})
        except Exception:
            results.append({"ok": False})
    return {"found": True, "all_ok": all(r["ok"] for r in results)}


def main() -> None:
    data = sys.stdin.buffer.read()
    (hl,) = struct.unpack(">I", data[:4])
    header = json.loads(data[4:4 + hl])
    pdf = data[4 + hl:]
    if has_javascript(pdf):
        fail("PDF_JS")
    if header["op"] == "sign":
        sys.stdout.buffer.write(sign(header, pdf))
    elif header["op"] == "verify":
        sys.stdout.write(json.dumps(verify(pdf)))
    else:
        fail("PDF_INVALID")


if __name__ == "__main__":
    main()
