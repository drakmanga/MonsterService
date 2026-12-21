<p align="center">
  <img src="frontend/favicon.svg" alt="Logo Monster Vault" width="96">
</p>

<h1 align="center">🐾 Monster Vault 🥤</h1>

<p align="center">
  Web app <strong>light</strong> e <strong>mobile-first</strong> per catalogare la propria collezione di lattine Monster Energy.<br>
  Foto, ricerca, lettura barcode e schede prodotto in un'interfaccia nero carbonio + verde neon.
</p>

> 💚 Progetto personale senza scopo commerciale. Non affiliato a Monster Energy; i marchi citati appartengono ai rispettivi proprietari.

## ✨ Funzioni principali

- 📷 **Scansione barcode con la fotocamera** del telefono.
- ⚡ **Flusso automatico**: se la lattina esiste apre la sua scheda, altrimenti prepara il form con il barcode già inserito.
- 🔎 **Ricerca nella collezione** per nome, linea, descrizione o barcode.
- 🖼️ **Foto personale** per ogni lattina, ridimensionata automaticamente lato server.
- 🌍 **Informazioni da Open Food Facts** con compilazione automatica di nome e linea quando il prodotto è riconosciuto.
- ✍️ **Modifica manuale** di nome, linea, descrizione e barcode.
- 💻 **Layout responsive**, comodo sia sul cellulare sia sul desktop.
- 🔔 **Avviso di scadenza del certificato HTTPS** direttamente nell'app.

## 🧩 Tecnologie

| Ambito | Tecnologie |
|---|---|
| Backend | 🐍 Python, FastAPI, Uvicorn |
| Database | 🗃️ SQLite |
| Frontend | 🌐 HTML, CSS e JavaScript senza framework |
| Barcode | 📷 BarcodeDetector quando disponibile, altrimenti ZXing |
| Immagini | 🖼️ Pillow |
| HTTPS | 🔐 certificato locale generato con mkcert |
| Produzione | 🖥️ container LXC Debian su Proxmox, servizi systemd |

## 🚀 Avvio in locale

### Requisiti

- 🐍 **Python 3.11+** consigliati.
- 🌍 Connessione Internet solo per il lookup dei prodotti su Open Food Facts.

```bash
git clone https://github.com/drakmanga/MonsterService.git
cd MonsterService/backend

python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/uvicorn main:app --host 0.0.0.0 --port 8000
```

Apri **http://localhost:8000**. Al primo avvio vengono creati automaticamente:

- `data/monster.db` per la collezione;
- `data/foto/` per le immagini caricate.

Il controllo di salute è disponibile su `GET /api/health`:

```json
{"status":"ok","service":"monster-vault"}
```

> 📷 **Fotocamera:** i browser la consentono solo in **HTTPS** oppure in `localhost`. Aprendo l'app in HTTP dal telefono la collezione funziona, ma la scansione potrebbe essere bloccata.

## 🔌 API principali

| Metodo | Endpoint | Funzione |
|---|---|---|
| `GET` | `/api/health` | Stato del servizio |
| `GET` | `/api/cans?q=...` | Elenco e ricerca delle lattine |
| `GET` | `/api/cans/{id}` | Dettaglio di una lattina |
| `POST` | `/api/cans` | Nuova lattina con eventuale foto |
| `PUT` | `/api/cans/{id}` | Modifica di una lattina |
| `DELETE` | `/api/cans/{id}` | Eliminazione di una lattina |
| `GET` | `/api/cans/barcode/{code}` | Ricerca nel proprio database tramite barcode |
| `GET` | `/api/lookup/{code}` | Informazioni prodotto da Open Food Facts, con cache locale |
| `GET` | `/api/cert-info` | Scadenza del certificato HTTPS |

## 🗂️ Struttura del progetto

```text
MonsterService/
├── backend/
│   ├── main.py              # API FastAPI e servizio dei file statici
│   ├── db.py                # SQLite e inizializzazione dello schema
│   └── requirements.txt     # Dipendenze Python
├── frontend/
│   ├── index.html           # Intera interfaccia web responsive
│   ├── zxing.min.js         # Lettore barcode
│   └── favicon.*            # Icone dell'app
├── data/                    # 💾 Database e foto: solo locali, non su Git
├── certs/                   # 🔐 Certificati e chiavi: solo locali, non su Git
├── docs/                    # 📝 Appunti decisionali: solo locali, non su Git
├── .gitignore
└── README.md
```

## 🔐 Dati privati e sicurezza

- 🗃️ Collezione e foto restano in `data/` e **non vengono pubblicate**.
- 🔑 Certificati e chiavi private restano in `certs/` e **non vengono pubblicati**.
- 📝 Gli appunti decisionali in `docs/` restano locali.
- ⚠️ L'app è personale e **non ha un sistema di login**: va usata solo in rete domestica o VPN, non esposta direttamente su Internet.

## 🛠️ Aggiornamento nell'LXC

L'installazione di produzione usa due servizi systemd: `monster-vault` per HTTP e `monster-vault-https` per HTTPS.

Dentro il container:

```bash
cd /opt/monster-vault
git pull
systemctl restart monster-vault monster-vault-https
```

Se sono cambiate le dipendenze, prima del riavvio:

```bash
backend/.venv/bin/pip install -r backend/requirements.txt
```

> 🔐 Per il servizio HTTPS servono `certs/server.pem` e `certs/server-key.pem` nel container. Questi file vengono generati e gestiti localmente, non sono inclusi nel repository.

## 📝 Note

- 🌍 I dati di Open Food Facts sono contribuiti dalla community: prima di salvare, vale la pena controllare nome e variante.
- 📱 Non è una PWA: è una normale web app da aprire nel browser, senza service worker o installazione obbligatoria.
- 💾 La cache dei lookup serve a evitare richieste ripetute per lo stesso barcode.

## 💚 Autore

Progetto realizzato da **[drakmanga](https://github.com/drakmanga)**.

<p align="center">Fatto con 💚 per tenere in ordine la propria collezione Monster.</p>
