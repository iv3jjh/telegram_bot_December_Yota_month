"""
handler/fine.py

Gestisce la chiusura delle attività radio:
- Ricezione del log (.adi / .adif) o chiusura senza log
- Registrazione nello storico e liberazione della frequenza nel DB
- Notifica e backup del file sul canale dedicato (LOG_CHANNEL_ID)
- Invio automatico del log alle API ufficiali di December YOTA Month
"""

import logging
from datetime import datetime, timezone
from telegram import Update, ReplyKeyboardMarkup, ReplyKeyboardRemove
from telegram.ext import ContextTypes, CommandHandler, ConversationHandler, MessageHandler, filters
from config import RICEZIONE_LOG_CHIUSURA, LOG_CHANNEL_ID, YOTA_API_KEY
from database.db import selectNominativo, isAttivo, getAttivi, addStorico, removeAttivo
from handler.sendLog_utils import checkFileExention, save_local_backup, upload_adif_to_yota
from handler.call import cancel

logger = logging.getLogger(__name__)

async def fineAttivazione(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Fase 1: Richiesta di chiusura attività, verifica operatore e richiesta log."""
    try:
        nominativo = selectNominativo(update.effective_user.id)
        if nominativo is None:
            await update.message.reply_text(
                "⚠️ Non risulti registrato. Usa prima il comando /call.",
                reply_markup=ReplyKeyboardRemove()
            )
            return ConversationHandler.END

        context.user_data["temp_nominativo"] = nominativo
        attivo = isAttivo(nominativo[1])

        if attivo is None:
            await update.message.reply_text(
                "ℹ️ Non risulti attualmente attivo in frequenza.\nUsa /attiva per iniziare un'attività.",
                reply_markup=ReplyKeyboardRemove()
            )
            return ConversationHandler.END

        noLogKeyboard = ReplyKeyboardMarkup(
            [["Chiudi senza Log"]],
            resize_keyboard=True,
            one_time_keyboard=True
        )

        await update.message.reply_text(
            f"🛑 *Richiesta di Chiusura per {attivo[1]}*\n\n"
            f"👤 Operatore: `{attivo[4]}`\n"
            f"〰️ Banda: `{attivo[2]}` | Modo: `{attivo[3]}`\n\n"
            "Per terminare l'attività e liberare la frequenza, carica il log.\n"
            "📂 Invia ora il file `.adi` o `.adif` qui in chat, oppure premi il pulsante in basso:",
            reply_markup=noLogKeyboard,
            parse_mode="Markdown"
        )

        return RICEZIONE_LOG_CHIUSURA

    except Exception as e:
        logger.error(f"Errore in fineAttivazione: {e}", exc_info=True)
        await update.message.reply_text("Si è verificato un errore durante la richiesta di chiusura.")
        return ConversationHandler.END


async def sendLog(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Fase 2: Ricezione del file o scelta chiusura senza log, backup e upload API."""
    try:
        # Recupero dell'operatore personale
        temp_nom = context.user_data.get("temp_nominativo")
        if not temp_nom:
            temp_nom = selectNominativo(update.effective_user.id)
            context.user_data["temp_nominativo"] = temp_nom

        if not temp_nom:
            await update.message.reply_text("Sessione non valida. Effettua prima /call.", reply_markup=ReplyKeyboardRemove())
            return ConversationHandler.END

        op_call = temp_nom[1]
        attivazione = getAttivi(op_call)

        if not attivazione:
            await update.message.reply_text("ℹ️ Sessione non trovata o già terminata.", reply_markup=ReplyKeyboardRemove())
            return ConversationHandler.END

        nome_chiusura = update.effective_user.first_name or update.effective_user.full_name or attivazione[4]
        ora_fine = datetime.now(timezone.utc).strftime("%H:%M")

        # Caso 1: Chiusura SENZA inviare il log
        if update.message.text and update.message.text.strip().lower() == "chiudi senza log":
            addStorico(
                call=attivazione[1],
                banda=attivazione[2],
                modo=attivazione[3],
                operatore=attivazione[4],
                oraInizio=attivazione[5],
                oraFine=ora_fine,
                withLog=False
            )
            removeAttivo(attivazione[4])

            # Notifica sul canale di log/backup
            if LOG_CHANNEL_ID:
                msg_canale = (
                    f"⚠️ AVVISO: {nome_chiusura} ha chiuso {attivazione[1]} SENZA inviare il log.\n"
                    f"Call: {attivazione[1]}\n"
                    f"Op: {attivazione[4]}\n"
                    f"〰️ Banda: {attivazione[2]}\n"
                    f"🔊 Modo: {attivazione[3]}\n"
                    f"🕒 Dalle: {attivazione[5]} alle {ora_fine} UTC"
                )
                try:
                    await context.bot.send_message(chat_id=LOG_CHANNEL_ID, text=msg_canale)
                except Exception as e:
                    logger.error(f"Errore invio avviso al canale di log ({LOG_CHANNEL_ID}): {e}")

            await update.message.reply_text(
                "⚠️ Attività chiusa *SENZA* caricare il file di log.\n"
                "La frequenza è ora libera. Ricordati di caricare il log a mano su events.ham-yota.com!",
                reply_markup=ReplyKeyboardRemove(),
                parse_mode="Markdown"
            )
            return ConversationHandler.END

        # Caso 2: Ricezione del File Log
        document = update.message.document
        if not document:
            await update.message.reply_text(
                "⚠️ Devi inviare un file di log (`.adi` o `.adif`) oppure premere *'Chiudi senza Log'*.",
                parse_mode="Markdown"
            )
            return RICEZIONE_LOG_CHIUSURA

        if not checkFileExention(document.file_name):
            await update.message.reply_text(
                "⚠️ Formato non valido! Il file deve avere estensione `.adi` o `.adif`.\nRiprova:",
                parse_mode="Markdown"
            )
            return RICEZIONE_LOG_CHIUSURA

        await update.message.reply_text("⏳ File ricevuto. Elaborazione, archiviazione backup e caricamento API in corso...")

        # Download del file da Telegram
        tg_file = await context.bot.get_file(document.file_id)
        file_bytes = await tg_file.download_as_bytearray()

        # Salvataggio backup locale sul disco del server
        try:
            save_local_backup(attivazione[1], attivazione[4], document.file_name, bytes(file_bytes))
        except Exception as e:
            logger.warning(f"Errore salvataggio backup locale su disco: {e}")

        # Invio copia di backup del file sul canale Telegram dedicato
        if LOG_CHANNEL_ID:
            caption_canale = (
                f"📝 Log Backup\n"
                f"Call: {attivazione[1]}\n"
                f"Op: {attivazione[4]}\n"
                f"👤 Telegram: {nome_chiusura}\n"
                f"〰️ Banda: {attivazione[2]}\n"
                f"🔊 Modo: {attivazione[3]}\n"
                f"🕒 Dalle: {attivazione[5]} alle {ora_fine} UTC\n"
                f"📂 File: {document.file_name}"
            )
            try:
                await context.bot.send_document(
                    chat_id=LOG_CHANNEL_ID,
                    document=document.file_id,
                    caption=caption_canale
                )
            except Exception as e:
                logger.error(f"Errore invio file al canale di backup ({LOG_CHANNEL_ID}): {e}")

        # Invio del log alle API YOTA ufficiali
        api_success, api_message = upload_adif_to_yota(
            station_call=attivazione[1],
            file_bytes=bytes(file_bytes),
            file_name=document.file_name,
            api_token=YOTA_API_KEY
        )

        # Registrazione su DB storico e rimozione da attivi
        addStorico(
            call=attivazione[1],
            banda=attivazione[2],
            modo=attivazione[3],
            operatore=attivazione[4],
            oraInizio=attivazione[5],
            oraFine=ora_fine,
            withLog=True
        )
        removeAttivo(attivazione[4])

        # Risposta all'utente
        if api_success:
            msg_risposta = (
                f"✅ *Attività terminata con successo!*\n\n"
                f"🆔 Stazione: `{attivazione[1]}`\n"
                f"👤 Operatore: `{attivazione[4]}`\n"
                f"〰️ Banda: `{attivazione[2]}` | Modo: `{attivazione[3]}`\n"
                f"🕒 Chiusura: `{ora_fine} UTC`\n\n"
                f"🌐 *Portale YOTA:* {api_message}\n"
                f"💾 *Backup:* Log archiviato con successo nel canale dedicato."
            )
        else:
            msg_risposta = (
                f"✅ *Attività terminata!*\n\n"
                f"🆔 Stazione: `{attivazione[1]}`\n"
                f"👤 Operatore: `{attivazione[4]}`\n"
                f"〰️ Banda: `{attivazione[2]}` | Modo: `{attivazione[3]}`\n"
                f"🕒 Chiusura: `{ora_fine} UTC`\n\n"
                f"💾 *Backup:* Log archiviato correttamente nel canale Telegram.\n"
                f"⚠️ *Portale YOTA:* {api_message}\n"
                f"👉 Se necessario, puoi caricare manualmente il file su: https://events.ham-yota.com/"
            )

        await update.message.reply_text(
            msg_risposta,
            reply_markup=ReplyKeyboardRemove(),
            parse_mode="Markdown"
        )
        return ConversationHandler.END

    except Exception as e:
        logger.error(f"Errore imprevisto in sendLog: {e}", exc_info=True)
        await update.message.reply_text(
            "Si è verificato un errore durante la chiusura dell'attività. Riprova con /fine.",
            reply_markup=ReplyKeyboardRemove()
        )
        return ConversationHandler.END


fine = ConversationHandler(
    entry_points=[CommandHandler("fine", fineAttivazione)],
    states={
        RICEZIONE_LOG_CHIUSURA: [
            MessageHandler(filters.Document.ALL, sendLog),
            MessageHandler(filters.TEXT & ~filters.COMMAND, sendLog),
        ],
    },
    fallbacks=[CommandHandler("cancel", cancel)],
)

def getFine() -> ConversationHandler:
    return fine
