async def edit_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        qid = context.args[0]
        qnum = int(context.args[1])
        ans = context.args[2].upper()
        if qid in quizzes and 1 <= qnum <= len(quizzes[qid]["questions"]):
            quizzes[qid]["questions"][qnum-1]["answer"] = ans
            save_q(quizzes)
            await update.message.reply_text(f"Q{qnum} ka answer badal diya - ab {ans} hai! Tu hi choose kiya!")
        else:
            await update.message.reply_text("ID ya Q number galat hai!")
    except:
        await update.message.reply_text("Aise likho: /edit 1 21 B - matlab ID 1, Q21, Answer B")

async def play_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    if not context.args:
        await update.message.reply_text("Aise likho: /play 1")
        return
    qid = context.args[0]
    if qid not in quizzes:
        await update.message.reply_text("Ye ID nahi mila. /myquizzes se dekho!")
        return
    if playing.get(chat_id):
        await update.message.reply_text("Pehle se chal raha hai! /stop likho!")
        return
    q = quizzes[qid]
    await update.message.reply_text(f"Quiz shuru: {q['title']} - {len(q['questions'])} Q")
    playing[chat_id] = True
    async def run():
        for item in q["questions"]:
            if not playing.get(chat_id):
                break
            try:
                opts = [item["options"][k] for k in ["A","B","C","D"]]
                correct = ord(item["answer"]) - 65
                await context.bot.send_poll(chat_id, item["q"], opts, type="quiz", correct_option_id=correct, is_anonymous=False)
            except Exception as e:
                print(f"Skip Q: {e}")
                continue
            for _ in range(int(q["time"])):
                if not playing.get(chat_id):
                    break
                await asyncio.sleep(1)
        playing[chat_id] = False
    asyncio.create_task(run())

async def on_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    txt = update.message.text or ""
    if txt.startswith("/"):
        return
    if uid not in drafts:
        return
    got = parse_questions(txt)
    if not got:
        await update.message.reply_text("Samajh nahi aaya! Aise bhejo:\nQ1. Question?\nA) ...\nB) ...\nC) ...\nD) ...\nAnswer: B - ye Answer TU likhega!")
        return
    drafts[uid]["questions"].extend(got)
    total = len(drafts[uid]["questions"])
    await update.message.reply_text(f"{len(got)} question add hue! Total: {total}\nJisme Answer nahi likha tha, usko abhi A mana hai, baad me /edit 1 21 B se TU badal sakta hai!")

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
app.add_handler(CommandHandler("time", set_time))
app.add_handler(CommandHandler("save", save_cmd))
app.add_handler(CommandHandler("myquizzes", myquizzes))
app.add_handler(CommandHandler("play", play_cmd))
app.add_handler(CommandHandler("stop", stop_cmd))
app.add_handler(CommandHandler("clear", clear_cmd))
app.add_handler(CommandHandler("edit", edit_cmd))
app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_text))
app.run_polling()
