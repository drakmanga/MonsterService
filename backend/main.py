"""Monster Vault — backend FastAPI.

Fase 2: API reale per le lattine (CRUD + upload foto + ricerca + lookup barcode).
Il frontend definitivo arriva nella fase 3 (vedi docs/ROADMAP.md, solo locale).
"""
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from PIL import Image

from db import FOTO_DIR, get_db

BASE_DIR = Path(__file__).resolve().parent
FRONTEND_DIR = BASE_DIR.parent / "frontend"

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
):
    if not name.strip():
        raise HTTPException(status_code=422, detail="Il nome e' obbligatorio")
    photo_path = None
    if photo and photo.filename:
        try:
            photo_path = save_photo(photo)
        except Exception:
            raise HTTPException(status_code=400, detail="Foto non valida")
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
