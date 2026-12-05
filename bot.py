async def on_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    txt = update.message.text or ""
    if txt.startswith("/"):
        return
    if uid not in drafts:
        return
    if drafts[uid].get("stage") != "collect":
        await update.message.reply_text("Pehle upar wale Q ke Option pe click karo, fir naya paste karna!")
        return
    got = parse_questions(txt)
    if not got:
        await update.message.reply_text("Samajh nahi aaya! Aise bhejo:\nQ1. Question?\nOption1\nOption2\nOption3\nOption4")
        return
    start_idx = len(drafts[uid]["questions"])
    drafts[uid]["questions"].extend(got)
    drafts[uid]["ans_idx"] = start_idx
    drafts[uid]["stage"] = "answering"
    await update.message.reply_text(f"{len(got)} question mile! Ab har ek ka Answer click karo!")
    await send_ans_q(update.effective_chat.id, uid, context)

def keep_alive():
    port = int(os.getenv("PORT", "10000"))
    class H(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200); self.end_headers(); self.wfile.write(b"OK")
        def do_HEAD(self):
            self.send_response(200); self.end_headers()
        def log_message(self, *a): pass
    HTTPServer(("0.0.0.0", port), H).serve_forever()

threading.Thread(target=keep_alive, daemon=True).start()
app = Application.builder().token(TOKEN).build()
app.add_handler(CommandHandler("start", start))
app.add_handler(CommandHandler("newquiz", newquiz))
app.add_handler(CommandHandler("done", done_cmd))
app.add_handler(CommandHandler("play", play_cmd))
app.add_handler(CommandHandler("stop", stop_cmd))
app.add_handler(CommandHandler("clear", clear_cmd))
app.add_handler(CommandHandler("myquizzes", myquizzes))
app.add_handler(CallbackQueryHandler(callback_handler))
app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_text))
async def on_error(update, context):
    print(f"Error: {context.error}")

app.add_error_handler(on_error)
app.run_polling(drop_pending_updates=True)
