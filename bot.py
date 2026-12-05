import os, json, re, asyncio, threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, ContextTypes, filters

TOKEN = os.getenv("BOT_TOKEN")
FILE = "quizzes.json"

def load_q():
    try:
        with open(FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except:
        return {}

def save_q(data):
    with open(FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

quizzes = load_q()
drafts = {}
playing = {}

def parse_questions(text):
    questions = []
    parts = re.split(r'(?m)^\s*(?:Q\s*)?\d+\s*[\.\)]\s*', text.strip())
    for block in parts:
        block = block.strip()
        if not block:
            continue
        lines = [l.strip() for l in block.splitlines() if l.strip()]
        if len(lines) < 5:
            continue
        q_text = lines[0]
        rest = lines[1:]
        opts = {}
        answer = None
        has_label = any(re.match(r'^\(?([A-D])\)?\s*[\.\)\:\-]\s*.+', l) for l in rest)
        if has_label:
            for line in rest:
                m_ans = re.match(r'^(Answer|Ans|Uttar|उत्तर|Correct)\s*[:\-]?\s*\(?([A-D])\)?', line, re.I)
                if m_ans:
                    answer = m_ans.group(2).upper()
                    continue
                m_opt = re.match(r'^\(?([A-D])\)?\s*[\.\)\:\-]\s*(.+)', line)
                if m_opt:
                    opts[m_opt.group(1).upper()] = m_opt.group(2).strip()
                    continue
        else:
            if len(rest) >= 4:
                for i in range(4):
                    opts[chr(65+i)] = rest[i]
                for al in rest[4:]:
                    m1 = re.match(r'^\(?([A-D])\)?$', al)
                    if m1:
                        answer = m1.group(1).upper()
                        break
                    m2 = re.match(r'^(Answer|Ans|Uttar|उत्तर|Correct)\s*[:\-]?\s*\(?([A-D])\)?', al, re.I)
                    if m2:
                        answer = m2.group(2).upper()
                        break
                    clean = al.replace("उत्तर","").replace("Answer","").replace("Ans","").replace(":","").replace("-","").strip()
                    for k, v in opts.items():
                        if clean.lower() == v.lower():
                            answer = k
                            break
                    if answer:
                        break
        if q_text and len(opts) == 4 and answer:
            questions.append({"q": q_text, "options": opts, "answer": answer})
    return questions

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Namaste! /newquiz <title> se naya quiz banao, fir questions paste karo, fir /time 25, fir /save, fir /myquizzes, fir /play <id>")

async def newquiz(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    title = " ".join(context.args) if context.args else "Mera Quiz"
    drafts[uid] = {"title": title, "questions": [], "time": 25}
    await update.message.reply_text(f"Title set: {title}\nAb 100 question paste kar de - 20-20 karke!")

async def set_time(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    if uid not in drafts:
        await update.message.reply_text("Pehle /newquiz karo!")
        return
    try:
        t = int(context.args[0])
        drafts[uid]["time"] = t
        await update.message.reply_text(f"Time set: {t} sec")
    except:
        await update.message.reply_text("Aise likho: /time 25")

async def save_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    if uid not in drafts:
        await update.message.reply_text("Pehle /newquiz karo, fir questions paste karo, fir /save karo!")
        return
    d = drafts[uid]
    if not d["questions"]:
        await update.message.reply_text("Koi question nahi hai! Pehle questions paste karo!")
        return
    nid = 1
    while str(nid) in quizzes:
        nid += 1
    quizzes[str(nid)] = d
    save_q(quizzes)
    del drafts[uid]
    await update.message.reply_text(f"Save ho gaya! ✅\nID: {nid}\nTitle: {d['title']}\nQuestions: {len(d['questions'])}\nAb /play {nid} likho!")

async def myquizzes(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not quizzes:
        await update.message.reply_text("Abhi koi quiz save nahi hai.")
        return
    txt = "Tere Quizzes:\n"
    for k, v in quizzes.items():
        txt += f"ID {k} - {v['title']} - {len(v['questions'])} Q\n"
    await update.message.reply_text(txt)

async def stop_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    playing[update.effective_chat.id] = False
    await update.message.reply_text("Quiz rok diya! Fir se /play <id> likh!")

async def clear_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    quizzes.clear()
    save_q(quizzes)
    await update.message.reply_text("Sab clear ho gaya!")

async def play_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    if not context.args:
        await update.message.reply_text("Aise likho: /play 1  - pehle /myquizzes se ID dekho!")
        return
    qid = context.args[0]
    if qid not in quizzes:
        await update.message.reply_text("Ye ID nahi mila. /myquizzes se sahi ID dekho!")
        return
    if playing.get(chat_id):
        await update.message.reply_text("Pehle se ek quiz chal raha hai! Rokne ke liye /stop likho!")
        return
    q = quizzes[qid]
    await update.message.reply_text(f"Quiz shuru: {q['title']} - {len(q['questions'])} Q - Har Q {q['time']} sec")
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
        if playing.get(chat_id) is not False:
            pass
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
        await update.message.reply_text("Samajh nahi aaya! Format aisa rakho:\nQ1. Question?\nOption1\nOption2\nOption3\nOption4\nAnswer: B")
        return
    drafts[uid]["questions"].extend(got)
    total = len(drafts[uid]["questions"])
    await update.message.reply_text(f"{len(got)} question add hue! Total: {total}\nAgle 20 paste karo! Jab 100 ho jaye to /time 25 fir /save likho!")

def keep_alive():
    port = int(os.getenv("PORT", "10000"))
    class H(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200); self.end_headers(); self.wfile.write(b"OK")
        def do_HEAD(self):
            self.send_response(200); self.end_headers()
        def log_message(self, *a): pass
    HTTPServer(("0.0.0.0", port), H).serve_forever()

if __name__ == "__main__":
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
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_text))
    app.run_polling()
