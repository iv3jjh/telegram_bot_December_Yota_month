"""
handler/admin.py

Comandi di amministrazione remota per la gestione del database e degli operatori via Telegram.
Riservati esclusivamente agli utenti presenti in ADMIN_IDS.
"""

from telegram import Update
from telegram.ext import ContextTypes, CommandHandler
from config import ADMIN_IDS
from database.db import removeAttivo, getAttivi, updateTeam, getNominativi, addStorico
from datetime import datetime, timezone

def is_admin(user_id: int) -> bool:
    return user_id in ADMIN_IDS

async def admin_help(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Mostra la lista dei comandi di amministrazione disponibili."""
    if not is_admin(update.effective_user.id):
        return

    msg = (
        "👑 *Pannello Amministrazione Bot YOTA*\n\n"
        "Comandi disponibili:\n"
        "🔹 `/admin_sblocca <CALL>` - Rimuove immediatamente un operatore dalla lista degli attivi\n"
        "🔹 `/admin_chiudi <CALL>` - Chiude l'attivazione salvandola nello storico e liberando la frequenza\n"
        "🔹 `/admin_setteam <CALL> <TEAM>` - Modifica il team associato all'operatore (es. `/admin_setteam IV3JJH II3YOTA`)\n"
        "🔹 `/admin_attivi` - Elenco dettagliato e raw di tutti gli operatori attualmente in frequenza\n"
        "🔹 `/admin_help` - Mostra questo messaggio di aiuto"
    )
    await update.message.reply_text(msg, parse_mode="Markdown")

async def admin_sblocca(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Sblocca forzatamente un operatore rimuovendolo dalla tabella attivi."""
    if not is_admin(update.effective_user.id):
        return

    if not context.args or len(context.args) < 1:
        await update.message.reply_text("⚠️ Sintassi errata. Usa: `/admin_sblocca <CALL_PERSONALE>`", parse_mode="Markdown")
        return

    operatore = context.args[0].upper().strip()
    attivo = getAttivi(operatore)

    if not attivo:
        await update.message.reply_text(f"ℹ️ Nessuna attivazione attiva trovata per l'operatore *{operatore}*.", parse_mode="Markdown")
        return

    removeAttivo(operatore)
    await update.message.reply_text(f"✅ Operatore *{operatore}* sbloccato e rimosso dalla frequenza con successo!", parse_mode="Markdown")

async def admin_chiudi(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Chiude forzatamente l'attivazione registrandola nello storico e liberando la frequenza."""
    if not is_admin(update.effective_user.id):
        return

    if not context.args or len(context.args) < 1:
        await update.message.reply_text("⚠️ Sintassi errata. Usa: `/admin_chiudi <CALL_PERSONALE>`", parse_mode="Markdown")
        return

    operatore = context.args[0].upper().strip()
    attivo = getAttivi(operatore)

    if not attivo:
        await update.message.reply_text(f"ℹ️ Nessuna attivazione attiva trovata per l'operatore *{operatore}*.", parse_mode="Markdown")
        return

    # Salva nello storico (attiviId, nominativo, banda, modo, operatore, ora)
    ora_fine = datetime.now(timezone.utc).strftime("%H:%M")
    addStorico(attivo[1], attivo[2], attivo[3], attivo[4], attivo[5], ora_fine, withLog=False)
    removeAttivo(operatore)

    await update.message.reply_text(
        f"✅ Attivazione di *{operatore}* su {attivo[1]} ({attivo[2]} {attivo[3]}) chiusa e salvata nello storico!",
        parse_mode="Markdown"
    )

async def admin_setteam(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Modifica il team assegnato a un operatore."""
    if not is_admin(update.effective_user.id):
        return

    if not context.args or len(context.args) < 2:
        await update.message.reply_text("⚠️ Sintassi errata. Usa: `/admin_setteam <CALL_PERSONALE> <TEAM>`\nEs: `/admin_setteam IV3JJH II3YOTA`", parse_mode="Markdown")
        return

    operatore = context.args[0].upper().strip()
    nuovo_team = context.args[1].upper().strip()

    success = updateTeam(operatore, nuovo_team)
    if success:
        await update.message.reply_text(f"✅ Team di *{operatore}* aggiornato con successo a *{nuovo_team}*!", parse_mode="Markdown")
    else:
        await update.message.reply_text(f"⚠️ Operatore *{operatore}* non trovato nel database registrazioni (`nominativi`).", parse_mode="Markdown")

async def admin_attivi(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Mostra i dettagli completi degli operatori attivi."""
    if not is_admin(update.effective_user.id):
        return

    attivi = getAttivi()
    if not attivi:
        await update.message.reply_text("ℹ️ Nessun operatore attualmente attivo.")
        return

    righe = ["📡 *Operatori Attualmente in Frequenza (Dettaglio Amministratore):*\n"]
    for r in attivi:
        righe.append(
            f"🆔 ID: `{r[0]}` | Op: *{r[4]}* | Call: *{r[1]}*\n"
            f"〰️ Banda: `{r[2]}` | Modo: `{r[3]}` | Dalle: `{r[5]}` UTC\n"
            "------------------------"
        )

    await update.message.reply_text("\n".join(righe), parse_mode="Markdown")

def getAdminHandlers() -> list:
    """Restituisce la lista di handler admin da registrare nell'applicazione."""
    return [
        CommandHandler("admin", admin_help),
        CommandHandler("admin_help", admin_help),
        CommandHandler("admin_sblocca", admin_sblocca),
        CommandHandler("admin_chiudi", admin_chiudi),
        CommandHandler("admin_setteam", admin_setteam),
        CommandHandler("admin_attivi", admin_attivi),
    ]
