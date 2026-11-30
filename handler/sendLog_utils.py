"""
handler/sendLog_utils.py

Utility per la validazione dei file di log ADIF (.adi/.adif),
il salvataggio di backup locale e l'invio alle API ufficiali di December YOTA Month.
"""

import os
import logging
import requests
from datetime import datetime, timezone

logger = logging.getLogger(__name__)

def checkFileExention(fileName: str | None) -> bool:
    """Verifica che il file abbia estensione .adi o .adif."""
    if not fileName:
        return False
    return fileName.lower().endswith(('.adi', '.adif'))

def save_local_backup(station_call: str, operator_call: str, file_name: str, file_bytes: bytes) -> str:
    """Salva una copia fisica del log nella cartella log_backups/ del server."""
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    backup_dir = os.path.join(base_dir, "log_backups")
    os.makedirs(backup_dir, exist_ok=True)

    timestamp_str = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    safe_name = f"{timestamp_str}_{station_call}_{operator_call}_{file_name}"
    file_path = os.path.join(backup_dir, safe_name)

    with open(file_path, "wb") as f:
        f.write(file_bytes)

    logger.info(f"Log salvato in backup locale: {file_path}")
    return file_path

def upload_adif_to_yota(station_call: str, file_bytes: bytes, file_name: str, api_token: str | None) -> tuple[bool, str]:
    """
    Invia il log ADIF al server centrale YOTA tramite le API ufficiali (DYM Bulletin p. 17).
    Endpoint: POST https://events.ham-yota.com/api/stations/<callsign_slug>/adif/upload
    Header: Authorization: Bearer <api_token>
    File: multipart/form-data con campo 'file'
    """
    if not api_token or api_token.strip() in ("", "LAMIACHIAVE"):
        logger.warning("YOTA_API_KEY non configurata o impostata al valore di default.")
        return False, "Chiave API YOTA non configurata nel file .env."

    slug = station_call.strip().lower()
    url = f"https://events.ham-yota.com/api/stations/{slug}/adif/upload"
    headers = {
        "Authorization": f"Bearer {api_token.strip()}"
    }
    files = {
        "file": (file_name, file_bytes, "application/octet-stream")
    }

    try:
        logger.info(f"Invio file {file_name} alle API YOTA per la stazione {slug}...")
        response = requests.post(url, headers=headers, files=files, timeout=30)
        
        if response.status_code in (200, 201, 202):
            try:
                data = response.json()
                msg = data.get("message") or "Log caricato con successo sul portale YOTA."
            except Exception:
                msg = "Log caricato con successo sul portale YOTA."
            logger.info(f"Upload API YOTA riuscito: {msg}")
            return True, msg
        else:
            try:
                data = response.json()
                err_detail = data.get("message") or data.get("error") or response.text
            except Exception:
                err_detail = response.text or f"HTTP {response.status_code}"
            
            logger.error(f"Errore API YOTA ({response.status_code}): {err_detail}")
            return False, f"Risposta server YOTA ({response.status_code}): {err_detail}"

    except requests.exceptions.RequestException as e:
        logger.error(f"Eccezione di connessione alle API YOTA: {e}")
        return False, f"Impossibile contattare il server YOTA: {e}"
