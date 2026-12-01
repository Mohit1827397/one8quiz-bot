from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, MessageHandler, CallbackQueryHandler, filters, ContextTypes
import json, os

TOKEN = os.getenv("BOT_TOKEN")
FILE = "quizzes.json"

def load():
    if os.path.exists(FILE):
        with open(FILE, "r", encoding="utf-8") as f: return json.load(f)
    return {}

def save_data(data):
    with open(FILE, "w", encoding="utf-8") as f: json.dump(data, f, ensure_ascii=False, indent=2)

quizzes = load()
temp = {} # chat_id -> {title, questions, current, time}

async def newquiz(update: Update, context: ContextTypes.DEFAULT_TYPE):
    title = " ".join(context.args) if context.args else "Mera Quiz"
    temp[update.effective_chat.id] = {"title": title, "questions": [], "current": 0, "time": 15}
    await update.message.reply_text(f"Title set ho gaya: *{title}*\n\nAb 100 question paste kar de.\nFormat:\nQ1. Question?\nA) Opt1\nB) Opt2\nC) Opt3\nD) Opt4", parse_mode="Markdown")

async def get_q(update: Update, context: ContextTypes.DEFAULT_TYPE):
    cid = update.effective_chat.id
    if cid not in temp: return
    text = update.message.text
    blocks = text.strip().split("\n\n")
    for block in blocks:
        lines = [l.strip() for l in block.strip().split("\n") if l.strip()]
        if len(lines) < 3: continue
        q = lines[0]
        opts = []
        for o in lines[1:5]:
            opts.append(o[3:].strip() if len(o)>2 and o[1]==')' else o)
        temp[cid]["questions"].append({"q": q, "opts": opts, "answer": None})
    temp[cid]["current"] = 0
    await update.message.reply_text(f"{len(temp[cid]['questions'])} question mil gaye! Ab sahi answer tick karo.")
    await ask_q(update, context)

async def ask_q(update, context):
    cid = update.effective_chat.id
    t = temp[cid]
    if t["current"] >= len(t["questions"]):
        await context.bot.send_message(cid, f"Sab save ho gaya!\n\nTime set karo: /time 15\nFir save karne ke liye: /save")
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
    await q.edit_message_text(f"Saved ✅ {t['questions'][t['current']]['opts'][idx]}")
    t["current"] += 1
    await ask_q(update, context)

async def set_time(update: Update, context: ContextTypes.DEFAULT_TYPE):
    cid = update.effective_chat.id
    if cid in temp:
        temp[cid]["time"] = int(context.args[0])
        await update.message.reply_text(f"Time set: {temp[cid]['time']} sec ✅\nAb /save likh de.")

async def save_quiz(update: Update, context: ContextTypes.DEFAULT_TYPE):
    cid = update.effective_chat.id
    t = temp[cid]
    qid = str(len(quizzes)+1)
    quizzes[qid] = {"title": t["title"], "questions": t["questions"], "time": t["time"]}
    save_data(quizzes)
    await update.message.reply_text(f"HO GAYA BHAI! ✅\n\nQuiz Save ho gaya!\nTitle: {t['title']}\nID: {qid}\nQuestions: {len(t['questions'])}\nTime: {t['time']} sec\n\nChannel pe daalne ke liye: /publish {qid}\nGroup me chalane ke liye group me jaake: /play {qid}\nList dekhne ke liye: /myquizzes")
    del temp[cid]

async def myquizzes(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not quizzes:
        await update.message.reply_text("Abhi koi quiz save nahi hai.")
        return
    txt = "Tere Saved Quiz:\n\n"
    for k,v in quizzes.items():
        txt += f"ID {k} - {v['title']} - {len(v['questions'])} Q - {v['time']} sec\n"
    await update.message.reply_text(txt)

async def publish(update: Update, context: ContextTypes.DEFAULT_TYPE):
    qid = context.args[0] if context.args else "1"
    if qid not in quizzes:
        await update.message.reply_text("Ye ID nahi mila. /myquizzes likh ke dekh.")
        return
    v = quizzes[qid]
    text = f"🎯 Quiz '{v['title']}'\n\n✏️ {len(v['questions'])} questions • ⏱️ {v['time']} sec\n\nNeeche se Start karo!"
    btns = [
        [InlineKeyboardButton("▶️ Start this quiz", callback_data=f"start_{qid}")],
        [InlineKeyboardButton("👥 Start quiz in group", callback_data=f"group_{qid}")],
        [InlineKeyboardButton("↗️ Share quiz", callback_data=f"share_{qid}")]
    ]
    await update.message.reply_text(text, reply_markup=InlineKeyboardMarkup(btns))

async def play(update: Update, context: ContextTypes.DEFAULT_TYPE):
    qid = context.args[0] if context.args else "1"
    if qid not in quizzes: return
    v = quizzes[qid]
    await update.message.reply_text(f"Quiz Start! {v['title']} - {len(v['questions'])} Q")
    for i,q in enumerate(v["questions"]):
        if q["answer"] is None: continue
        await context.bot.send_poll(chat_id=update.effective_chat.id, question=f"Q{i+1}. {q['q']}", options=q["opts"], type="quiz", correct_option_id=q["answer"], open_period=v["time"], is_anonymous=False)

async def btn_cb(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    data = q.data
    if data.startswith("ans_"):
        await ans_cb(update, context)
        return
    if data.startswith("start_"):
        qid = data.split("_")[1]
        # is chat me hi chala do
        update.message = q.message
        context.args = [qid]
        # fake update ke liye direct play logic
        v = quizzes[qid]
        await context.bot.send_message(q.message.chat.id, f"Quiz Start! {v['title']}")
        for i,qq in enumerate(v["questions"]):
            await context.bot.send_poll(chat_id=q.message.chat.id, question=f"Q{i+1}. {qq['q']}", options=qq["opts"], type="quiz", correct_option_id=qq["answer"], open_period=v["time"], is_anonymous=False)
    elif data.startswith("group_"):
        await q.edit_message_text("Group me chalane ke liye:\n1. Bot ko Group me Add karke Admin banao\n2. Group me likho: /play " + data.split("_")[1])
    elif data.startswith("share_"):
        await q.edit_message_text("Is message ko Forward karke Share kar de! Ya ID bhej de: /play " + data.split("_")[1])

app = Application.builder().token(TOKEN).build()
app.add_handler(CommandHandler("newquiz", newquiz))
app.add_handler(CommandHandler("time", set_time))
app.add_handler(CommandHandler("save", save_quiz))
app.add_handler(CommandHandler("myquizzes", myquizzes))
app.add_handler(CommandHandler("publish", publish))
app.add_handler(CommandHandler("play", play))
app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, get_q))
app.add_handler(CallbackQueryHandler(btn_cb))
print("Bot chal raha hai...")
app.run_polling()