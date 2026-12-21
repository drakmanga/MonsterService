"""Monster Vault — backend FastAPI.

Fase 2: API reale per le lattine (CRUD + upload foto + ricerca + lookup barcode).
Il frontend definitivo arriva nella fase 3 (vedi docs/ROADMAP.md, solo locale).
"""
import io
import json
import os
import urllib.request
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

from cryptography import x509
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from PIL import Image

from db import FOTO_DIR, get_db

BASE_DIR = Path(__file__).resolve().parent
ROOT_DIR = BASE_DIR.parent
FRONTEND_DIR = ROOT_DIR / "frontend"
CERT_FILE = Path(os.environ.get("CERT_FILE", str(ROOT_DIR / "certs" / "server.pem")))

FOTO_DIR.mkdir(parents=True, exist_ok=True)


@asynccontextmanager
async def lifespan(app: FastAPI):
    conn = get_db()
    conn.close()
    yield


app = FastAPI(title="Monster Vault API", lifespan=lifespan)


# ---------- utility ----------

def row_to_dict(row) -> dict:
    d = dict(row)
    d["photo_url"] = f"/foto/{Path(d['photo_path']).name}" if d.get("photo_path") else None
    return d


def save_photo(upload: UploadFile) -> str:
    """Ridimensiona la foto (max 1200px, JPEG q82) e la salva in data/foto."""
    dest = FOTO_DIR / f"{uuid.uuid4().hex}.jpg"
    image = Image.open(upload.file).convert("RGB")
    image.thumbnail((1200, 1200))
    image.save(dest, "JPEG", quality=82)
    return str(dest)


def delete_photo(photo_path) -> None:
    if photo_path:
        Path(photo_path).unlink(missing_ok=True)


# ---------- lookup prodotti via Open Food Facts (con cache locale) ----------

OFF_API = "https://world.openfoodfacts.org/api/v2/product/{code}.json?fields=product_name,product_name_it,brands,quantity,categories,generic_name,image_front_url"
OFF_UA = "MonsterVault/1.0 (collezione personale; https://github.com/drakmanga/MonsterService)"
ALLOWED_IMAGE_HOSTS = ("images.openfoodfacts.org", "static.openfoodfacts.org")


def suggest_line(name: str) -> str:
    n = name.lower()
    for key, line in [("vr46", "VR46"), ("ultra", "Ultra"), ("java", "Java"),
                      ("juice", "Juice"), ("import", "Import"), ("zero", "Zero Sugar")]:
        if key in n:
            return line
    return ""


def off_lookup(code: str) -> dict:
    req = urllib.request.Request(OFF_API.format(code=code), headers={"User-Agent": OFF_UA})
    with urllib.request.urlopen(req, timeout=15) as r:
        data = json.load(r)
    if data.get("status") != 1:
        return {"found": False}
    p = data["product"]
    name = (p.get("product_name_it") or p.get("product_name") or "").strip()
    brands = (p.get("brands") or "").strip()
    full_name = name
    if brands and brands.lower() not in name.lower():
        full_name = f"{brands} {name}".strip()
    return {
        "found": True,
        "name": full_name,
        "brands": brands,
        "quantity": p.get("quantity") or "",
        "categories": p.get("categories") or "",
        "image_url": p.get("image_front_url") or "",
        "line_suggestion": suggest_line(full_name),
        "source": "Open Food Facts",
    }


def save_photo_from_url(url: str) -> str:
    """Scarica una foto solo da host consentiti (anti-SSRF) e la salva ridimensionata."""
    host = urlparse(url).hostname or ""
    if not any(host == h or host.endswith("." + h) for h in ALLOWED_IMAGE_HOSTS):
        raise HTTPException(status_code=400, detail="Fonte foto non consentita")
    req = urllib.request.Request(url, headers={"User-Agent": OFF_UA})
    with urllib.request.urlopen(req, timeout=20) as r:
        data = r.read()
    dest = FOTO_DIR / f"{uuid.uuid4().hex}.jpg"
    image = Image.open(io.BytesIO(data)).convert("RGB")
    image.thumbnail((1200, 1200))
    image.save(dest, "JPEG", quality=82)
    return str(dest)


def find_can(conn, can_id: int):
    row = conn.execute("SELECT * FROM cans WHERE id = ?", (can_id,)).fetchone()
    if not row:
        conn.close()
        raise HTTPException(status_code=404, detail="Lattina non trovata")
    return row


# ---------- endpoint ----------

@app.get("/api/health")
def health():
    return {"status": "ok", "service": "monster-vault"}


@app.get("/api/cert-info")
def cert_info():
    """Scadenza del certificato HTTPS in uso, per il banner di avviso nel frontend."""
    if not CERT_FILE.exists():
        return {"available": False}
    try:
        cert = x509.load_pem_x509_certificate(CERT_FILE.read_bytes())
        expires = getattr(cert, "not_valid_after_utc", None)
        if expires is None:  # cryptography < 42
            expires = cert.not_valid_after.replace(tzinfo=timezone.utc)
        days = (expires - datetime.now(timezone.utc)).days
        return {
            "available": True,
            "not_after": expires.date().isoformat(),
            "days_left": days,
            "expiring_soon": days <= 30,
        }
    except Exception as e:
        return {"available": False, "error": str(e)}


@app.get("/api/cans")
def list_cans(q: str = ""):
    """Lista lattine, con ricerca opzionale ?q= su nome/linea/descrizione/barcode."""
    conn = get_db()
    if q.strip():
        like = f"%{q.strip()}%"
        rows = conn.execute(
            """SELECT * FROM cans
               WHERE name LIKE ? OR line LIKE ? OR description LIKE ? OR barcode LIKE ?
               ORDER BY created_at DESC""",
            (like, like, like, like),
        ).fetchall()
    else:
        rows = conn.execute("SELECT * FROM cans ORDER BY created_at DESC").fetchall()
    conn.close()
    return [row_to_dict(r) for r in rows]


@app.get("/api/cans/barcode/{code}")
def get_by_barcode(code: str):
    """Lookup per barcode (flusso scanner): 404 se non in collezione."""
    conn = get_db()
    row = conn.execute("SELECT * FROM cans WHERE barcode = ?", (code.strip(),)).fetchone()
    conn.close()
    if not row:
        raise HTTPException(status_code=404, detail="Barcode non in collezione")
    return row_to_dict(row)


@app.get("/api/lookup/{code}")
def lookup_product(code: str):
    """Info prodotto da Open Food Facts, con cache SQLite per non ripetere le richieste."""
    code = code.strip()
    if not code.isdigit() or not (8 <= len(code) <= 14):
        raise HTTPException(status_code=422, detail="Barcode non valido")
    conn = get_db()
    row = conn.execute("SELECT payload FROM lookup_cache WHERE barcode = ?", (code,)).fetchone()
    if row:
        conn.close()
        result = json.loads(row["payload"])
        result["cached"] = True
        return result
    try:
        result = off_lookup(code)
    except Exception:
        conn.close()
        raise HTTPException(status_code=502, detail="Servizio info prodotti non raggiungibile")
    conn.execute("INSERT OR REPLACE INTO lookup_cache (barcode, payload) VALUES (?, ?)",
                 (code, json.dumps(result)))
    conn.commit()
    conn.close()
    result["cached"] = False
    return result


@app.get("/api/cans/{can_id}")
def get_can(can_id: int):
    conn = get_db()
    row = find_can(conn, can_id)
    conn.close()
    return row_to_dict(row)


@app.post("/api/cans", status_code=201)
def create_can(
    name: str = Form(...),
    line: str = Form("Altra"),
    description: str = Form(""),
    barcode: str = Form(""),
    photo: UploadFile | None = File(None),
    photo_url: str = Form(""),
):
    if not name.strip():
        raise HTTPException(status_code=422, detail="Il nome e' obbligatorio")
    photo_path = None
    if photo and photo.filename:
        try:
            photo_path = save_photo(photo)
        except Exception:
            raise HTTPException(status_code=400, detail="Foto non valida")
    elif photo_url.strip():
        photo_path = save_photo_from_url(photo_url.strip())
    conn = get_db()
    cur = conn.execute(
        "INSERT INTO cans (name, line, description, barcode, photo_path) VALUES (?,?,?,?,?)",
        (name.strip(), line.strip() or "Altra", description.strip(), barcode.strip(), photo_path),
    )
    conn.commit()
    row = conn.execute("SELECT * FROM cans WHERE id = ?", (cur.lastrowid,)).fetchone()
    conn.close()
    return row_to_dict(row)


@app.put("/api/cans/{can_id}")
def update_can(
    can_id: int,
    name: str = Form(...),
    line: str = Form("Altra"),
    description: str = Form(""),
    barcode: str = Form(""),
    photo: UploadFile | None = File(None),
    photo_url: str = Form(""),
):
    conn = get_db()
    row = find_can(conn, can_id)
    new_photo = None
    if photo and photo.filename:
        try:
            new_photo = save_photo(photo)
        except Exception:
            conn.close()
            raise HTTPException(status_code=400, detail="Foto non valida")
        delete_photo(row["photo_path"])
    elif photo_url.strip():
        new_photo = save_photo_from_url(photo_url.strip())
        delete_photo(row["photo_path"])
    conn.execute(
        """UPDATE cans SET name=?, line=?, description=?, barcode=?,
           photo_path=COALESCE(?, photo_path) WHERE id=?""",
        (name.strip(), line.strip() or "Altra", description.strip(), barcode.strip(), new_photo, can_id),
    )
    conn.commit()
    updated = conn.execute("SELECT * FROM cans WHERE id = ?", (can_id,)).fetchone()
    conn.close()
    return row_to_dict(updated)


@app.delete("/api/cans/{can_id}")
def delete_can(can_id: int):
    conn = get_db()
    row = find_can(conn, can_id)
    conn.execute("DELETE FROM cans WHERE id = ?", (can_id,))
    conn.commit()
    conn.close()
    delete_photo(row["photo_path"])
    return {"deleted": can_id}


# ---------- frontend e foto ----------

app.mount("/foto", StaticFiles(directory=FOTO_DIR), name="foto")
app.mount("/assets", StaticFiles(directory=FRONTEND_DIR), name="assets")


@app.get("/")
def index():
    return FileResponse(FRONTEND_DIR / "index.html", headers={"Cache-Control": "no-cache"})


@app.get("/sw.js")
def service_worker():
    # scope radice: serve l'header Service-Worker-Allowed
    return FileResponse(FRONTEND_DIR / "sw.js", media_type="application/javascript",
                        headers={"Service-Worker-Allowed": "/", "Cache-Control": "no-cache"})


@app.get("/manifest.webmanifest")
def manifest():
    return FileResponse(FRONTEND_DIR / "manifest.webmanifest",
                        media_type="application/manifest+json")
