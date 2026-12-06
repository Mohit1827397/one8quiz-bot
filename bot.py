import os, json, re, asyncio, threading, random
from http.server import BaseHTTPRequestHandler, HTTPServer
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, MessageHandler, CallbackQueryHandler, ContextTypes, filters, PollAnswerHandler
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
scores = {}
poll_map = {}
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
        has_label = any(re.match(r'^\(?([A-D])\)?\s*[\.\)\:\-]\s*.+', l) for l in rest)
        if has_label:
            for line in rest:
                m_opt = re.match(r'^\(?([A-D])\)?\s*[\.\)\:\-]\s*(.+)', line)
                if m_opt:
                    opts[m_opt.group(1).upper()] = m_opt.group(2).strip()
        else:
            if len(rest) >= 4:
                for i in range(4):
                    opts[chr(65+i)] = rest[i]
        if q_text and len(opts) == 4:
            questions.append({"q": q_text, "options": opts, "answer": None})
    return questions
async def send_ans_q(chat_id, uid, context):
    d = drafts[uid]
    idx = d["ans_idx"]
    if idx >= len(d["questions"]):
        await context.bot.send_message(chat_id, f"Ho gaya! Total {len(d['questions'])} Q ke Answer set ho gaye! Aur paste karo ya /done likho!")
        d["stage"] = "collect"
        return
    q = d["questions"][idx]
    total = len(d["questions"])
    text = f"Q{idx+1}. {q['q']}\n\nA) {q['options']['A']}\nB) {q['options']['B']}\nC) {q['options']['C']}\nD) {q['options']['D']}\n\n({idx+1}/{total}) - Sahi wale pe click kar!"
    kb = [[InlineKeyboardButton(q['options']['A'], callback_data=f"pick|{idx}|A")],[InlineKeyboardButton(q['options']['B'], callback_data=f"pick|{idx}|B")],[InlineKeyboardButton(q['options']['C'], callback_data=f"pick|{idx}|C")],[InlineKeyboardButton(q['options']['D'], callback_data=f"pick|{idx}|D")]]
    await context.bot.send_message(chat_id, text, reply_markup=InlineKeyboardMarkup(kb))
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Namaste! /newquiz se shuru karo\n/newquiz science physics\nFir Questions paste karo - turant Option aayenge, click karo!")
async def newquiz(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    title = " ".join(context.args) if context.args else "Mera Quiz"
    drafts[uid] = {"title": title, "questions": [], "time": 25, "shuffle": "no", "stage": "collect", "ans_idx": 0}
    await update.message.reply_text(f"Title set: {title}\nAb aise bhejo:\nQ1. Question?\nOption1\nOption2\nOption3\nOption4\n\nJaise hi bhejoge, har Q ke Option button me aa jayenge, tu click karke Answer batayega!")
async def done_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    if uid not in drafts or not drafts[uid]["questions"]:
        await update.message.reply_text("Pehle /newquiz karke Questions paste karo!")
        return
    if drafts[uid].get("stage") == "answering":
        await update.message.reply_text("Pehle sab Q ke Answer click karke complete karo, fir /done likhna!")
        return
    for qq in drafts[uid]["questions"]:
        if not qq.get("answer"):
            await update.message.reply_text("Kuch Q ka Answer abhi baki hai, pehle click karo!")
            return
    drafts[uid]["stage"] = "time"
    kb = [[InlineKeyboardButton("10 sec", callback_data="time|10"), InlineKeyboardButton("15 sec", callback_data="time|15")],[InlineKeyboardButton("20 sec", callback_data="time|20"), InlineKeyboardButton("25 sec", callback_data="time|25")],[InlineKeyboardButton("30 sec", callback_data="time|30")]]
    await update.message.reply_text("Please set a time limit for questions.", reply_markup=InlineKeyboardMarkup(kb))
async def send_shuffle(chat_id, context):
    kb = [[InlineKeyboardButton("Shuffle All", callback_data="shuffle|all"), InlineKeyboardButton("No Shuffle", callback_data="shuffle|no")],[InlineKeyboardButton("Only Questions", callback_data="shuffle|q"), InlineKeyboardButton("Only Answers", callback_data="shuffle|a")]]
    await context.bot.send_message(chat_id, "Shuffle questions and answer options?", reply_markup=InlineKeyboardMarkup(kb))
async def send_card(chat_id, qid, context):
    q = quizzes[qid]
    txt = f"{q['title']}  Nobody answered\n{len(q['questions'])} question  •  {q['time']} sec  •  {q['shuffle']}"
    kb = [[InlineKeyboardButton("Start this quiz", callback_data=f"start|{qid}")],[InlineKeyboardButton("Start quiz in group", callback_data=f"group|{qid}")],[InlineKeyboardButton("Share quiz", callback_data=f"share|{qid}")],[InlineKeyboardButton("Edit quiz", callback_data=f"edit|{qid}")],[InlineKeyboardButton("Quiz stats", callback_data=f"stats|{qid}")]]
    await context.bot.send_message(chat_id, txt, reply_markup=InlineKeyboardMarkup(kb))
async def callback_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    uid = query.from_user.id
    data = query.data
    if data.startswith("pick|"):
        _, idx, choice = data.split("|")
        idx = int(idx)
        if uid not in drafts:
            return
        d = drafts[uid]
        d["questions"][idx]["answer"] = choice
        await query.edit_message_text(f"Saved: {d['questions'][idx]['options'][choice]}")
        nxt = idx + 1
        d["ans_idx"] = nxt
        if nxt < len(d["questions"]):
            await send_ans_q(query.message.chat_id, uid, context)
        else:
            await context.bot.send_message(query.message.chat_id, f"Ho gaya! Total {len(d['questions'])} Q ke Answer set ho gaye! Aur paste karo ya /done likho!")
            d["stage"] = "collect"
        return
    if data.startswith("time|"):
        t = int(data.split("|")[1])
        if uid in drafts:
            drafts[uid]["time"] = t
            drafts[uid]["stage"] = "shuffle"
            await query.edit_message_text(f"{t} sec select kiya!")
            await send_shuffle(query.message.chat_id, context)
        return
    if data.startswith("shuffle|"):
        mode = data.split("|")[1]
        if uid not in drafts:
            return
        d = drafts[uid]
        d["shuffle"] = mode
        if mode == "all":
            random.shuffle(d["questions"])
            for qq in d["questions"]:
                opts = list(qq["options"].values())
                ans_text = qq["options"][qq["answer"]]
                random.shuffle(opts)
                new_opts = {chr(65+i): opts[i] for i in range(4)}
                new_ans = [k for k,v in new_opts.items() if v == ans_text][0]
                qq["options"] = new_opts
                qq["answer"] = new_ans
        elif mode == "q":
            random.shuffle(d["questions"])
        elif mode == "a":
            for qq in d["questions"]:
                opts = list(qq["options"].values())
                ans_text = qq["options"][qq["answer"]]
                random.shuffle(opts)
                new_opts = {chr(65+i): opts[i] for i in range(4)}
                new_ans = [k for k,v in new_opts.items() if v == ans_text][0]
                qq["options"] = new_opts
                qq["answer"] = new_ans
        nid = 1
        while str(nid) in quizzes:
            nid += 1
        quizzes[str(nid)] = {"title": d["title"], "questions": d["questions"], "time": d["time"], "shuffle": mode}
        save_q(quizzes)
        del drafts[uid]
        await query.edit_message_text("Quiz created.")
        await send_card(query.message.chat_id, str(nid), context)
        return
    if data.startswith("start|"):
        qid = data.split("|")[1]
        await do_play(query.message.chat_id, qid, context)
        return
    if data.startswith("group|"):
        qid = data.split("|")[1]
        await query.message.reply_text(f"Group me: Bot ko Group me add karke Admin banao, fir Group me likho: /play {qid}")
        return
    if data.startswith("share|"):
        qid = data.split("|")[1]
        await query.message.reply_text(f"Share link:\nt.me/{context.bot.username}?start=play_{qid}")
        return
    if data.startswith("edit|"):
        qid = data.split("|")[1]
        await query.message.reply_text(f"Edit ke liye: /edit {qid} 21 B likho")
        return
    if data.startswith("stats|"):
        qid = data.split("|")[1]
        q = quizzes.get(qid, {})
        await query.message.reply_text(f"Title: {q.get('title')}\nQuestions: {len(q.get('questions',[]))}\nTime: {q.get('time')} sec")
        return
async def do_play(chat_id, qid, context):
    if qid not in quizzes:
        await context.bot.send_message(chat_id, "Ye ID nahi mila!")
        return
    if playing.get(chat_id):
        await context.bot.send_message(chat_id, "Pehle se chal raha hai! /stop likho!")
        return
    q = quizzes[qid]
    await context.bot.send_message(chat_id, f"Get ready for the quiz '{q['title']}'\n\n{len(q['questions'])} question\n{q['time']} seconds per question\nVotes are visible to the quiz owner\n\nPress /stop to stop it.")
    await asyncio.sleep(2)
    playing[chat_id] = True
    scores[chat_id] = {}
    async def run():
        for idx, item in enumerate(q["questions"]):
            if not playing.get(chat_id):
                break
            try:
                opts = [item["options"][k] for k in ["A","B","C","D"]]
                correct = ord(item["answer"]) - 65
                msg = await context.bot.send_poll(chat_id, f"[{idx+1}/{len(q['questions'])}] {item['q']}", opts, type="quiz", correct_option_id=correct, is_anonymous=False, open_period=int(q["time"]))
                poll_map[msg.poll.id] = {"chat": chat_id, "correct": correct, "qid": qid}
            except Exception as e:
                print(e)
                continue
            for _ in range(int(q["time"])):
                if not playing.get(chat_id):
                    break
                await asyncio.sleep(1)
        playing[chat_id] = False
        sc = scores.get(chat_id, {})
        if sc:
            sorted_users = sorted(sc.values(), key=lambda x: (-x["correct"], x["time"]))
            txt = f"The quiz '{q['title']}' has finished!\n\n{len(q['questions'])} questions answered\n\n"
            medals = ["1st", "2nd", "3rd"]
            for i, u in enumerate(sorted_users[:10]):
                m = medals[i] if i < 3 else f"{i+1}th"
                mins = int(u['time'] // 60)
                secs = int(u['time'] % 60)
                txt += f"{m} #{u['name']} - {u['correct']} ({mins} min {secs} sec)\n"
            txt += "\nCongratulations to the winners!"
            await context.bot.send_message(chat_id, txt)
        else:
            await context.bot.send_message(chat_id, f"The quiz '{q['title']}' has finished!\n\nNobody answered")
    asyncio.create_task(run())
async def on_poll_answer(update, context):
    ans = update.poll_answer
    pid = ans.poll_id
    if pid not in poll_map:
        return
    info = poll_map[pid]
    chat_id = info["chat"]
    if chat_id not in scores:
        scores[chat_id] = {}
    uid = ans.user.id
    name = ans.user.first_name or "Player"
    if ans.user.username:
        name = ans.user.username
    if uid not in scores[chat_id]:
        scores[chat_id][uid] = {"name": name, "correct": 0, "time": 0}
    if ans.option_ids and ans.option_ids[0] == info["correct"]:
        scores[chat_id][uid]["correct"] += 1
    scores[chat_id][uid]["time"] += 5
async def play_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text("Aise likho: /play 1")
        return
    await do_play(update.effective_chat.id, context.args[0], context)
async def stop_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    playing[update.effective_chat.id] = False
    await update.message.reply_text("Quiz rok diya!")
async def clear_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    quizzes.clear()
    save_q(quizzes)
    await update.message.reply_text("Sab clear ho gaya!")
async def myquizzes(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not quizzes:
        await update.message.reply_text("Abhi koi quiz save nahi hai.")
        return
    txt = "Tere Quizzes:\n"
    for k, v in quizzes.items():
        txt += f"ID {k} - {v['title']} - {len(v['questions'])} Q\n"
    await update.message.reply_text(txt)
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
async def on_error(update, context):
    print(f"Error: {context.error}")
app = Application.builder().token(TOKEN).build()
app.add_error_handler(on_error)
app.add_handler(CommandHandler("start", start))
app.add_handler(CommandHandler("newquiz", newquiz))
app.add_handler(CommandHandler("done", done_cmd))
app.add_handler(CommandHandler("play", play_cmd))
app.add_handler(CommandHandler("stop", stop_cmd))
app.add_handler(CommandHandler("clear", clear_cmd))
app.add_handler(CommandHandler("myquizzes", myquizzes))
app.add_handler(CallbackQueryHandler(callback_handler))
app.add_handler(PollAnswerHandler(on_poll_answer))
app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_text))
app.run_polling(drop_pending_updates=True)
