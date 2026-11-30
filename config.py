"""
config.py

Contiene tutte le configurazioni principali del bot, incluse:

Variabili d'ambiente (TOKEN Telegram, ID canale, API key YOTA)

Stati della conversazione

Liste dinamiche caricate da un JSON (nominativi, bande, modi)

Semplificando le operazioni di configurazione
"""

import os
import json
from dotenv import load_dotenv

load_dotenv()

# Setup 
BOT_TOKEN = os.getenv("BOT_TOKEN")
log_chan_raw = os.getenv("LOG_CHANNEL_ID")
LOG_CHANNEL_ID = int(log_chan_raw.strip()) if log_chan_raw and log_chan_raw.strip().lstrip("-").isdigit() else None
YOTA_API_KEY = os.getenv("YOTA_API_KEY")

# Admin Telegram IDs (separati da virgola in .env, default con l'ID dell'utente se non specificato)
admin_ids_raw = os.getenv("ADMIN_IDS", "1117430713")
ADMIN_IDS = [int(x.strip()) for x in admin_ids_raw.split(",") if x.strip().isdigit()]

# Caricamento delle liste (usando percorso assoluto rispetto al file)
CONFIG_JSON_PATH = os.path.join(os.path.dirname(__file__), "config_data.json")
with open(CONFIG_JSON_PATH, 'r') as cf:
    configData = dict(json.load(cf))

NOMINATIVI_SPECIALI = configData.get("nominativi",[])
BANDE_DATA = configData.get("bande",[])
MODI_DATA = configData.get("modi",[])

NOMINATIVO, BANDA, NEW_BANDA, MODO ,NEW_MODO, SET_CALL, SET_TEAM , RICEZIONE_LOG_CHIUSURA = range(8)

CMDS = (
    "Comandi disponibili:\n"
    "📜 /regole - Mostra le regole\n"
    "🔔 /notifiche - Gestisci le notifiche (in arrivo)\n"
    "🆔 /call - Aggiungi / Modifica il tuo nominativo personale\n"
    "📡 /attiva - Inizia una nuova attivazione\n"
    "🛠️ /modifica - modifica la tua attuale attivazione\n"
    "📤 /caricalog - Invia direttamente il file di log (in arrivo)\n"
    "📝 /lista - Vedi chi è attualmente in frequenza\n"
    "🛑 /fine - Termina la tua attivazione corrente\n"
    "⚙️ /comandi - Lista dei comandi disponibili\n"
)
