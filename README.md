<p align="center">
  <img src="frontend/favicon.svg" alt="Logo Monster Vault" width="80">
</p>

# Monster Vault

Applicazione web leggera e mobile-first per gestire una collezione personale di lattine Monster Energy. L'interfaccia scura, con accenti verde neon, consente di consultare le lattine da telefono e desktop.

## Funzionalità

- Acquisizione del barcode tramite la fotocamera del dispositivo.
- Scelta tra più lattine con lo stesso barcode e aggiunta di ulteriori varianti.
- Apertura automatica della scheda se il barcode è già presente nella collezione.
- Predisposizione del form di inserimento con barcode già compilato per i nuovi prodotti.
- Ricerca per nome, linea, descrizione o barcode.
- Caricamento e ridimensionamento automatico delle fotografie.
- Recupero delle informazioni prodotto da Open Food Facts, con cache locale.
- Compilazione automatica di nome e linea quando il prodotto è riconosciuto.
- Modifica manuale di tutti i dati della lattina.
- Layout responsive per telefono e desktop.
- Monitoraggio della scadenza del certificato HTTPS direttamente nell'applicazione.

## Architettura

| Componente | Implementazione |
|---|---|
| Backend | Python, FastAPI e Uvicorn |
| Database | SQLite |
| Frontend | HTML, CSS e JavaScript senza framework |
| Lettura barcode | BarcodeDetector, quando supportato, con ZXing come alternativa |
| Elaborazione immagini | Pillow |
| HTTPS | Certificato locale generato con mkcert |
| Produzione | Container LXC Debian 12 su Proxmox con servizi systemd |

## Requisiti

- Python 3.11 o successivo (versione consigliata per l'ambiente di sviluppo).
- Connessione Internet per interrogare Open Food Facts. La consultazione della collezione locale non dipende da questo servizio.

## Installazione locale

```bash
git clone https://github.com/drakmanga/MonsterService.git
cd MonsterService/backend

python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/uvicorn main:app --host 0.0.0.0 --port 8000
```

L'applicazione sarà disponibile su **http://localhost:8000**. Al primo avvio vengono creati automaticamente:

- `data/monster.db`, contenente la collezione;
- `data/foto/`, contenente le immagini caricate.

L'endpoint di controllo è `GET /api/health`:

```json
{"status":"ok","service":"monster-vault"}
```

### Accesso alla fotocamera

I browser consentono l'uso della fotocamera soltanto in **HTTPS** oppure in `localhost`. In HTTP sulla rete locale la consultazione della collezione resta disponibile, ma la scansione del barcode può essere bloccata dal browser.

## API

| Metodo | Endpoint | Descrizione |
|---|---|---|
| `GET` | `/api/health` | Stato del servizio |
| `GET` | `/api/cans?q=...` | Elenco e ricerca delle lattine |
| `GET` | `/api/cans/{id}` | Dettaglio di una lattina |
| `POST` | `/api/cans` | Inserimento di una lattina con eventuale fotografia |
| `PUT` | `/api/cans/{id}` | Aggiornamento di una lattina |
| `DELETE` | `/api/cans/{id}` | Eliminazione di una lattina |
| `GET` | `/api/cans/barcode/{code}/matches` | Tutte le lattine con quel barcode, inclusi i duplicati |
| `GET` | `/api/lookup/{code}` | Informazioni da Open Food Facts con cache locale |
| `GET` | `/api/cert-info` | Scadenza del certificato HTTPS |

## Scansione con barcode duplicati

Lo scanner gestisce tre casi:

| Corrispondenze | Comportamento |
|---|---|
| Nessuna | Apre il form di inserimento con il barcode già compilato e avvia il lookup del prodotto. |
| Una | Apre direttamente la scheda della lattina. |
| Più di una | Mostra il pannello «Ci sono queste» per scegliere quale scheda aprire. |

Ogni corrispondenza mostra fotografia, nome, linea e descrizione. Il pulsante «Aggiungi un'altra» apre un nuovo form con lo stesso barcode e avvia il lookup del prodotto, senza aprire automaticamente la tastiera.

## Struttura del progetto

```text
MonsterService/
├── backend/
│   ├── main.py              # API FastAPI e file statici
│   ├── db.py                # Accesso SQLite e inizializzazione dello schema
│   └── requirements.txt     # Dipendenze Python
├── frontend/
│   ├── index.html           # Interfaccia web responsive
│   ├── zxing.min.js         # Lettore barcode
│   └── favicon.*            # Icone dell'applicazione
├── data/                    # Database e fotografie, esclusi da Git
├── certs/                   # Certificati e chiavi, esclusi da Git
├── docs/                    # Appunti locali, esclusi da Git
├── .gitignore
└── README.md
```

## Dati e sicurezza

- La collezione e le fotografie sono salvate in `data/` e non vengono pubblicate nel repository.
- Certificati e chiavi private sono conservati in `certs/` e non vengono pubblicati.
- Gli appunti decisionali in `docs/` restano locali.
- L'applicazione non implementa autenticazione. Deve essere utilizzata esclusivamente in rete domestica o tramite VPN e non esposta direttamente su Internet.

## Aggiornamento nell'LXC

La produzione utilizza due servizi systemd: `monster-vault` per HTTP e `monster-vault-https` per HTTPS.

All'interno del container:

```bash
cd /opt/monster-vault
git pull
systemctl restart monster-vault monster-vault-https
```

Se sono state modificate le dipendenze, installarle prima del riavvio:

```bash
backend/.venv/bin/pip install -r backend/requirements.txt
```

Per HTTPS sono necessari `certs/server.pem` e `certs/server-key.pem` nel container. Questi file sono gestiti localmente e non sono inclusi nel repository.

## Note operative

- Le informazioni di Open Food Facts sono fornite dalla community. È consigliabile verificare nome e variante prima del salvataggio.
- La cache delle ricerche evita richieste ripetute per lo stesso barcode.
- L'applicazione non è una PWA e non richiede service worker o installazione dal browser.

## Autore

Progetto realizzato da [drakmanga](https://github.com/drakmanga).

---

Progetto personale senza scopo commerciale. Non affiliato a Monster Energy; i marchi citati appartengono ai rispettivi proprietari.
