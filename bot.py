import asyncio, json, os, re, threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, MessageHandler, CallbackQueryHandler, filters, ContextTypes

TOKEN = os.getenv("9210721468:AAEhFSfpmF-faMHs2f3U05RQiwL01VsUkX4")
FILE = "quizzes.json"

def run_server():
    port = int(os.environ.get("PORT", 10000))
    server = HTTPServer(('0.0.0.0', port), BaseHTTPRequestHandler)
    server.serve_forever()
threading.Thread(target=run_server, daemon=True).start()

def load():
    if os.path.exists(FILE):
        with open(FILE, "r", encoding="utf-8") as f: return json.load(f)
    return {}
def save_data(data):
    with open(FILE, "w", encoding="utf-8") as f: json.dump(data, f, ensure_ascii=False, indent=2)

quizzes = load()
temp = {}
playing = {}

async def newquiz(update: Update, context: ContextTypes.DEFAULT_TYPE):
    title = " ".join(context.args) if context.args else "Mera Quiz"
    temp[update.effective_chat.id] = {"title": title, "questions": [], "current": 0, "time": 25}
    await update.message.reply_text(f"Title set: {title}\nAb 100 question paste kar de.")

async def get_q(update: Update, context: ContextTypes.DEFAULT_TYPE):
    cid = update.effective_chat.id
    if cid not in temp: return
    text = update.message.text
    parts = re.split(r'\n(?=\d+\.)', text.strip())
    for block in parts:
        block = block.strip()
        if not block: continue
        m_q = re.match(r'(\d+\.\s*.*?)\n?(?=\s*A\))', block, re.DOTALL)
        if not m_q: continue
        q_text = re.sub(r'^\d+\.\s*', '', m_q.group(1).strip()).strip()
        rest = block[m_q.end():]
        opts = re.split(r'\s*(?=[B-D]\))', rest.strip())
        clean_opts = []
        for o in opts:
            o = o.strip()
            if len(o) > 2 and o[1] == ')': clean_opts.append(o[3:].strip())
            elif o: clean_opts.append(o)
        if len(clean_opts) >= 4:
            temp[cid]["questions"].append({"q": q_text, "opts": clean_opts[:4], "answer": None})
    temp[cid]["current"] = 0
    await update.message.reply_text(f"{len(temp[cid]['questions'])} question mil gaye! Ab sahi answer tick karo.")
    await ask_q(update, context)

async def ask_q(update, context):
    cid = update.effective_chat.id
    t = temp[cid]
    if t["current"] >= len(t["questions"]):
        await context.bot.send_message(cid, "Sab save ho gaya!\nTime: /time 25\nSave: /save")
        return
    q = t["questions"][t["current"]]
    text = f"Q{t['current']+1}. {q['q']}\n\n" + "\n".join(q['opts'])
    btns = [[InlineKeyboardButton(o, callback_data=f"ans_{i}")] for i,o in enumerate(q['opts'])]
    await context.bot.send_message(cid, text, reply_markup=InlineKeyboardMarkup(btns))

async def ans_cb(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    cid = update.effective_chat.id
    if cid not in temp: return
    idx = int(q.data.split("_")[1])
    t = temp[cid]
    t["questions"][t["current"]]["answer"] = idx
    await q.edit_message_text(f"Saved: {t['questions'][t['current']]['opts'][idx]}")
    t["current"] += 1
    await ask_q(update, context)

async def set_time(update: Update, context: ContextTypes.DEFAULT_TYPE):
    cid = update.effective_chat.id
    if cid in temp:
        temp[cid]["time"] = int(context.args[0])
        await update.message.reply_text(f"Time set: {temp[cid]['time']} sec\nAb /save likh de.")

async def save_quiz(update: Update, context: ContextTypes.DEFAULT_TYPE):
    cid = update.effective_chat.id
    t = temp[cid]
    qid = str(len(quizzes)+1)
    quizzes[qid] = {"title": t["title"], "questions": t["questions"], "time": t["time"]}
    save_data(quizzes)
    await update.message.reply_text(f"HO GAYA! Title: {t['title']} ID: {qid} Questions: {len(t['questions'])} Time: {t['time']} sec\nChannel pe: /publish {qid}\nGroup me: /play {qid}\nRokne ke liye: /stop")
    del temp[cid]

async def rename(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if len(context.args) < 2:
        await update.message.reply_text("Aise likh: /rename 1 SCIENCE QUIZ")
        return
    qid = context.args[0]
    new_title = " ".join(context.args[1:])
    if qid not in quizzes: return
    quizzes[qid]["title"] = new_title
    save_data(quizzes)
    await update.message.reply_text(f"Title badal gaya! Ab Title hai: {new_title}")

async def edit(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if len(context.args) < 2:
        await update.message.reply_text("Aise likh:\nBanate time: /edit 85 A\nSave ke baad: /edit 3 85 A")
        return
    cid = update.effective_chat.id
    if cid in temp and len(context.args) == 2:
        try:
            qnum = int(context.args[0]) - 1
            ans_idx = ["A", "B", "C", "D"].index(context.args[1].upper())
            temp[cid]["questions"][qnum]["answer"] = ans_idx
            await update.message.reply_text(f"Ho gaya! Q{context.args[0]} ka sahi answer ab {context.args[1].upper()} hai.")
            return
        except:
            await update.message.reply_text("Aise likh: /edit 85 A")
            return
    if len(context.args) == 3:
        qid = context.args[0]
        try:
            qnum = int(context.args[1]) - 1
            ans_idx = ["A", "B", "C", "D"].index(context.args[2].upper())
            if qid not in quizzes:
                await update.message.reply_text("Ye ID nahi mila.")
                return
            quizzes[qid]["questions"][qnum]["answer"] = ans_idx
            save_data(quizzes)
            await update.message.reply_text(f"Ho gaya! ID {qid} ke Q{context.args[1]} ka sahi answer ab {context.args[2].upper()} hai.")
            return
        except:
            await update.message.reply_text("Aise likh: /edit 3 85 A")
            return

async def myquizzes(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not quizzes:
        await update.message.reply_text("Abhi koi quiz save nahi hai.")
        return
    txt = "Tere Saved Quiz:\n"
    for qid in quizzes:
        v = quizzes[qid]
        txt = txt + "ID " + qid + " - " + v["title"] + "\n"
    await update.message.reply_text(txt)

async def publish(update: Update, context: ContextTypes.DEFAULT_TYPE):
    qid = context.args[0] if context.args else "1"
    if qid not in quizzes: return
    v = quizzes[qid]
    text = f"Quiz '{v['title']}'\n\n{len(v['questions'])} questions - {v['time']} sec"
    btns = [
        [InlineKeyboardButton("Start this quiz", callback_data=f"start_{qid}")],
        [InlineKeyboardButton("Start quiz in group", callback_data=f"group_{qid}")],
        [InlineKeyboardButton("Share quiz", callback_data=f"share_{qid}")]
    ]
    await update.message.reply_text(text, reply_markup=InlineKeyboardMarkup(btns))

async def play(update: Update, context: ContextTypes.DEFAULT_TYPE):
    cid = update.effective_chat.id
    qid = context.args[0] if context.args else "1"
    if qid not in quizzes:
        await update.message.reply_text("Ye ID nahi mila.")
        return
    v = quizzes[qid]
    playing[cid] = True
    await update.message.reply_text(f"Quiz Start! {v['title']}\nPehle Q1 aayega, 25 sec baad Q2 aayega.\nRokne ke liye /stop likh.")
    for i,q in enumerate(v["questions"]):
        if not playing.get(cid, False):
            await update.message.reply_text("Quiz rok diya!")
            break
        if q["answer"] is None: continue
        await context.bot.send_poll(chat_id=cid, question=f"Q{i+1}. {q['q']}", options=q["opts"], type="quiz", correct_option_id=q["answer"], open_period=v["time"], is_anonymous=False)
        if i < len(v["questions"]) - 1:
            await asyncio.sleep(v["time"] + 2)

async def stop(update: Update, context: ContextTypes.DEFAULT_TYPE):
    cid = update.effective_chat.id
    playing[cid] = False
    await update.message.reply_text("Quiz rok diya! Fir se /play 1 likh.")

async def btn_cb(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    data = q.data
    if data.startswith("ans_"):
        await ans_cb(update, context)
        return
    if data.startswith("start_"):
        qid = data.split("_")[1]
        v = quizzes[qid]
        playing[q.message.chat.id] = True
        await context.bot.send_message(q.message.chat.id, f"Quiz Start! {v['title']}")
        for i,qq in enumerate(v["questions"]):
            if not playing.get(q.message.chat.id, False): break
            await context.bot.send_poll(chat_id=q.message.chat.id, question=f"Q{i+1}. {qq['q']}", options=qq["opts"], type="quiz", correct_option_id=qq["answer"], open_period=v["time"], is_anonymous=False)
            if i < len(v["questions"]) - 1:
                await asyncio.sleep(v["time"] + 2)
    elif data.startswith("group_"):
        await q.edit_message_text("Group me chalane ke liye: Bot ko Group me Add karke Admin banao, fir Group me likho: /play " + data.split("_")[1])
    elif data.startswith("share_"):
        await q.edit_message_text("Forward karke Share kar de! ID: /play " + data.split("_")[1])

app = Application.builder().token(TOKEN).build()
app.add_handler(CommandHandler("newquiz", newquiz))
app.add_handler(CommandHandler("time", set_time))
app.add_handler(CommandHandler("save", save_quiz))
app.add_handler(CommandHandler("rename", rename))
app.add_handler(CommandHandler("edit", edit))
app.add_handler(CommandHandler("myquizzes", myquizzes))
app.add_handler(CommandHandler("publish", publish))
app.add_handler(CommandHandler("play", play))
app.add_handler(CommandHandler("stop", stop))
app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, get_q))
app.add_handler(CallbackQueryHandler(btn_cb))
print("Bot chal raha hai...")
app.run_polling()
