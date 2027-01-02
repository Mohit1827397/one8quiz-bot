import os, json, time, threading, random, re, asyncio
from datetime import datetime, timedelta, timezone
from flask import Flask
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, CallbackQueryHandler, PollAnswerHandler, ContextTypes, filters

TOKEN = os.environ.get("BOT_TOKEN")
QUIZ_FILE = os.environ.get("QUIZ_FILE", "quizzes.json")
CHANNEL_FILE = os.environ.get("CHANNEL_FILE", "channel.txt")
BOT_USERNAME = os.environ.get("BOT_USERNAME", "One8QuizMasterBot")
CHANNEL_LINK = os.environ.get("CHANNEL_LINK", "https://t.me/GyanYoddhaquiz")
USERS_FILE = os.environ.get("USERS_FILE", "users.json")
ADMIN_ID = os.environ.get("ADMIN_ID", "").strip()

app_flask = Flask("bot")
@app_flask.route('/')
def home():
    return "Bot is Live!", 200
def run_flask():
    app_flask.run(host="0.0.0.0", port=int(os.environ.get("PORT", 10000)))
threading.Thread(target=run_flask, daemon=True).start()

def normalize_question(q):
    if not isinstance(q, dict):
        return None
    if "options" in q and "question" in q:
        opts = [str(o).strip() for o in q["options"]][:4]
        if len(opts) < 4:
            return None
        return {"question": str(q["question"]).strip(), "options": opts,
                "correct": int(q.get("correct", q.get("answer", 0)))}
    raw = q.get("opts", [])
    if not raw:
        return None
    parts = re.split(r"\(([A-D])\)", str(raw[0]))
    found = {}
    for i in range(1, len(parts) - 1, 2):
        found[parts[i]] = parts[i + 1].strip().strip(",")
    opts = [found.get(x, "-") for x in "ABCD"]
    question = re.sub(r"^\s*\d+\.\s*", "", str(q.get("q", ""))).strip()
    correct = int(q.get("answer", 0))
    if len(raw) > 1:
        m = re.search(r"\(([A-D])\)", str(raw[1]))
        if m:
            correct = "ABCD".index(m.group(1))
    return {"question": question, "options": opts, "correct": correct}

def load_quizzes():
    if not os.path.exists(QUIZ_FILE):
        return {}
    try:
        with open(QUIZ_FILE, 'r', encoding='utf-8') as f:
            data = json.load(f)
    except Exception:
        return {}
    if not isinstance(data, dict):
        return {}
    out = {}
    for qid, quiz in data.items():
        if not isinstance(quiz, dict):
            continue
        qs = []
        for item in quiz.get("questions", []):
            nq = normalize_question(item)
            if nq and nq["question"]:
                qs.append(nq)
        if qs:
            out[str(qid)] = {"title": quiz.get("title", "Mera Quiz"), "questions": qs,
                             "time": int(quiz.get("time", 25)), "owner": quiz.get("owner")}
    return out

def save_quizzes():
    with open(QUIZ_FILE, 'w', encoding='utf-8') as f:
        json.dump(quizzes, f, ensure_ascii=False, indent=2)
import base64, urllib.request, urllib.error
GH_TOKEN = os.environ.get("GITHUB_TOKEN", "").strip()
GH_API = "https://api.github.com/repos/Mohit1827397/one8quiz-bot"

def gh_req(method, path, data=None):
    req = urllib.request.Request(GH_API + path, method=method,
        data=json.dumps(data).encode() if data else None,
        headers={"Authorization": "Bearer " + GH_TOKEN,
                 "Accept": "application/vnd.github+json",
                 "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req) as r:
            return json.loads(r.read().decode() or "{}")
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        raise

def gh_branch():
    if gh_req("GET", "/git/ref/heads/backup"):
        return
    main = gh_req("GET", "/git/ref/heads/main")
    gh_req("POST", "/git/refs", {"ref": "refs/heads/backup",
           "sha": main["object"]["sha"]})

def gh_download():
    try:
        gh_branch()
        f = gh_req("GET", "/contents/quizzes.json?ref=backup")
        if f:
            with open(QUIZ_FILE, "wb") as fh:
                fh.write(base64.b64decode(f["content"]))
            print("GitHub se quiz load ho gaya")
    except Exception as e:
        print("GitHub load fail:", e)

gh_download()

def save_quizzes():
    with open(QUIZ_FILE, "w", encoding="utf-8") as f:
        json.dump(quizzes, f, ensure_ascii=False, indent=2)
    try:
        gh_branch()
        f = gh_req("GET", "/contents/quizzes.json?ref=backup")
        data = {"message": "quiz backup", "branch": "backup",
                "content": base64.b64encode(json.dumps(
                    quizzes, ensure_ascii=False, indent=2).encode()).decode()}
        if f:
            data["sha"] = f["sha"]
        gh_req("PUT", "/contents/quizzes.json", data)
        print("GitHub backup ho gaya")
    except Exception as e:
        print("GitHub save fail:", e)
quizzes = load_quizzes()
user_state = {}
active = {}

# Separate user registry: quiz data in quizzes.json is never modified here.
def load_users():
    try:
        remote = gh_req("GET", "/contents/users.json?ref=backup")
        if remote and remote.get("content"):
            data = json.loads(base64.b64decode(remote["content"]).decode("utf-8"))
            if isinstance(data, dict):
                with open(USERS_FILE, "w", encoding="utf-8") as f:
                    json.dump(data, f, ensure_ascii=False, indent=2)
                return data
    except Exception as e:
        print("GitHub users load fail:", e)
    try:
        with open(USERS_FILE, encoding="utf-8") as f:
            data = json.load(f)
            return data if isinstance(data, dict) else {}
    except (FileNotFoundError, json.JSONDecodeError):
        return {}

users = load_users()

def save_users():
    try:
        with open(USERS_FILE, "w", encoding="utf-8") as f:
            json.dump(users, f, ensure_ascii=False, indent=2)
        gh_branch()
        remote = gh_req("GET", "/contents/users.json?ref=backup")
        data = {"message": "user registry backup", "branch": "backup",
                "content": base64.b64encode(json.dumps(
                    users, ensure_ascii=False, indent=2).encode("utf-8")).decode()}
        if remote:
            data["sha"] = remote["sha"]
        gh_req("PUT", "/contents/users.json", data)
        print("GitHub users backup ho gaya")
    except Exception as e:
        print("GitHub users save fail:", e)

def track_user(user):
    if not user:
        return
    uid = str(user.id)
    now = time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime())
    record = users.get(uid, {})
    record.update({"id": user.id,
                   "name": " ".join(x for x in [user.first_name, user.last_name] if x),
                   "username": user.username or "",
                   "last_seen": now})
    record.setdefault("first_seen", now)
    users[uid] = record
    save_users()

def get_channel():
    if os.environ.get("CHANNEL_ID"):
        return os.environ["CHANNEL_ID"]
    if os.path.exists(CHANNEL_FILE):
        return open(CHANNEL_FILE, encoding='utf-8').read().strip() or None
    return None

def format_question(number, q):
    opts_text = "\n".join(f"{chr(65+i)}) {o}" for i, o in enumerate(q['options']))
    return f"Q{number}\n{q['question']}\n\n{opts_text}"

def card_text(qid):
    q = quizzes[qid]
    return (f"📦 Quiz • ❤️📚 [{q['title']}] 📚❤️\n"
            f"📝 {len(q['questions'])} questions • ⏳ {q.get('time',25)} sec\n\n"
            f"🎯 Useful for All Competitive Exams")

def card_keyboard(qid):
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("Start this quiz", url=f"https://t.me/{BOT_USERNAME}?start=play_{qid}")],
        [InlineKeyboardButton("Start quiz in group", url=f"https://t.me/{BOT_USERNAME}?startgroup=play_{qid}")],
        [InlineKeyboardButton("Share quiz", switch_inline_query=f"play_{qid}")],
        [InlineKeyboardButton("✏️ Edit Quiz", callback_data=f"editquiz_{qid}")],
        [InlineKeyboardButton("📢 Send to channel", callback_data=f"sendch_{qid}")],
    ])

async def send_card(bot, chat_id, qid):
    await bot.send_message(chat_id, card_text(qid), reply_markup=card_keyboard(qid))

async def send_backup(bot, chat_id):
    try:
        save_quizzes()
        
    except Exception:
        pass

def resolve_id(text):
    text = str(text).strip()
    if text in quizzes:
        return text
    try:
        return list(quizzes.keys())[int(text) - 1]
    except Exception:
        return None

async def start(update, context):
    track_user(update.effective_user)
    if context.args and context.args[0].startswith("play_"):
        context.args = [context.args[0][5:]]
        await play(update, context)
        return
    await update.message.reply_text(
        "Namaste! 🙏\n\n/newquiz - Naya quiz banao\n/myquizzes - Mere quizzes\n"
        "/play <ID> - Quiz khelo\n/stop - Quiz roko + Final Result\n"
        "/publish <number> - Card bhejo\n/setchannel @channel - Channel set karo")

async def myid(update, context):
    await update.message.reply_text(f"Your Telegram ID: {update.effective_user.id}")

async def users_cmd(update, context):
    if not ADMIN_ID or str(update.effective_user.id) != ADMIN_ID:
        await update.message.reply_text("⛔ यह कमांड केवल Admin के लिए है।")
        return
    if not users:
        await update.message.reply_text("अभी तक किसी यूज़र ने /start नहीं किया है।")
        return
    lines = [f"👥 Total Bot Users: {len(users)}", ""]
    for n, (uid, data) in enumerate(sorted(users.items(), key=lambda x: x[1].get("last_seen", ""), reverse=True), 1):
        name = data.get("name") or "Name not available"
        username = f"@{data['username']}" if data.get("username") else "No username"
        lines.append(f"{n}. {name} ({username})\nID: {uid}\nLast active: {data.get('last_seen', 'Unknown')}\n")
    message = "\n".join(lines)
    for start_index in range(0, len(message), 3500):
        await update.message.reply_text(message[start_index:start_index + 3500])


async def dashboard(update, context):
    user = update.effective_user
    if not user:
        return
    record = users.get(str(user.id), {})
    stats = record.get("stats", {})
    played = int(stats.get("quizzes_played", 0))
    answered = int(stats.get("questions_answered", 0))
    correct = int(stats.get("correct_answers", 0))
    accuracy = (correct / answered * 100) if answered else 0
    history = stats.get("history", [])[-5:]
    lines = [
        "🎓 ONE8 QUIZ MASTER | STUDENT DASHBOARD",
        "━━━━━━━━━━━━━━━━━━━━",
        f"👤 {user.full_name}",
        "",
        f"🎯 Quizzes completed: {played}",
        f"📝 Questions answered: {answered}",
        f"✅ Correct answers: {correct}",
        f"📊 Accuracy: {accuracy:.1f}%",
        "",
        "🕘 RECENT QUIZ HISTORY"
    ]
    if history:
        for item in reversed(history):
            lines.append(f"• {item.get('title', 'Quiz')}: {item.get('correct', 0)}/{item.get('answered', 0)} correct")
    else:
        lines.append("Abhi koi completed quiz history nahi hai. Quiz khelna shuru karein!")
    await update.message.reply_text("\n".join(lines))


# Global leaderboard: students are ranked across every chat where this bot runs.
IST = timezone(timedelta(hours=5, minutes=30))

def leaderboard_period_keys(now=None):
    now = now or datetime.now(IST)
    iso = now.isocalendar()
    return f"{iso.year}-W{iso.week:02d}", now.strftime("%Y-%m")

def leaderboard_keyboard():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("🏆 All-Time Champion", callback_data="lb_all")],
        [InlineKeyboardButton("🗓️ Monthly Top 3", callback_data="lb_month")],
        [InlineKeyboardButton("📅 Weekly Top 10", callback_data="lb_week")],
    ])

def leaderboard_rows(mode):
    week_key, month_key = leaderboard_period_keys()
    rows = []
    limit = 1 if mode == "all" else (10 if mode == "week" else 3)
    for uid, record in users.items():
        stats = record.get("stats", {})
        if mode == "all":
            data = stats
        else:
            periods = record.get("leaderboard_periods", {})
            data = (periods.get("weekly", {}).get(week_key, {}) if mode == "week"
                    else periods.get("monthly", {}).get(month_key, {}))
        answered = int(data.get("questions_answered", 0) or 0)
        correct = int(data.get("correct_answers", 0) or 0)
        played = int(data.get("quizzes_played", 0) or 0)
        if answered <= 0 and played <= 0:
            continue
        accuracy = (correct / answered * 100) if answered else 0.0
        rows.append({"uid": int(record.get("id", uid)),
                     "name": record.get("name") or "Student",
                     "username": record.get("username") or "",
                     "played": played, "answered": answered,
                     "correct": correct, "accuracy": accuracy})
    rows.sort(key=lambda x: (x["correct"], x["accuracy"], x["played"]), reverse=True)
    return rows[:limit]

async def send_leaderboard(update, context, mode="week", edit=False):
    labels = {"all": "🏆 ALL-TIME CHAMPION",
              "month": "🗓️ MONTHLY LEADERBOARD | TOP 3",
              "week": "📅 WEEKLY LEADERBOARD | TOP 10"}
    heading = labels.get(mode, labels["week"])
    rows = leaderboard_rows(mode)
    if not rows:
        body = f"🎓 ONE8 QUIZ MASTER\n{heading}\n\nAbhi is period mein koi completed quiz record nahi hai."
    else:
        medals = ["🥇", "🥈", "🥉"]
        lines = ["🎓 ONE8 QUIZ MASTER", heading, "━━━━━━━━━━━━━━━━━━━━"]
        for i, item in enumerate(rows):
            rank = medals[i] if i < 3 else f"{i+1}."
            username = f"@{item['username']}" if item["username"] else "Username unavailable"
            lines.append(
                f"{rank} {item['name']}\n"
                f"   {username} | ID: {item['uid']}\n"
                f"   ✅ Correct: {item['correct']} | 🎯 Quizzes: {item['played']}\n"
                f"   📊 Accuracy: {item['accuracy']:.1f}%"
            )
        lines.append("\nRanking: Correct answers → Accuracy → Quizzes completed")
        body = "\n\n".join(lines)
    if edit and update.callback_query:
        await update.callback_query.edit_message_text(body, reply_markup=leaderboard_keyboard())
    else:
        await update.effective_message.reply_text(body, reply_markup=leaderboard_keyboard())
    # Telegram may restrict access to some profile photos; never block the leaderboard.
    for i, item in enumerate(rows):
        try:
            photos = await context.bot.get_user_profile_photos(user_id=item["uid"], limit=1)
            if photos.total_count and photos.photos:
                photo = photos.photos[0][-1].file_id
                rank = ["🥇", "🥈", "🥉"][i] if i < 3 else f"#{i+1}"
                username = f"@{item['username']}" if item["username"] else "Username unavailable"
                caption = (f"{rank} {item['name']}\n{username}\nTelegram ID: {item['uid']}\n"
                           f"Correct: {item['correct']} | Quizzes: {item['played']} | Accuracy: {item['accuracy']:.1f}%")
                await context.bot.send_photo(chat_id=update.effective_chat.id, photo=photo, caption=caption)
        except Exception as e:
            print("Leaderboard profile photo unavailable:", e)

async def leaderboard(update, context):
    await send_leaderboard(update, context, "week")

async def leaderboard_callback(update, context):
    query = update.callback_query
    await query.answer()
    mode = query.data.removeprefix("lb_")
    if mode in ("all", "month", "week"):
        await send_leaderboard(update, context, mode, edit=True)

async def newquiz(update, context):
    uid = update.effective_user.id
    user_state[uid] = {'step': 'title', 'title': 'Mera Quiz', 'questions': []}
    await update.message.reply_text("📝 Naya Quiz!\n\nPehle quiz ka naam bhejo, jaise:\nChapter 7 - Lucent Chemistry")

def parse_questions(text):
    lines = [l.strip() for l in text.split('\n') if l.strip()]
    parsed, cur = [], None
    for line in lines:
        m = re.match(r'^(?:Q|प्रश्न|Question)?\s*\.?\s*(\d+)\s*[\.\)]?\s*(.*)', line, re.IGNORECASE)
        opt = re.match(r'^([A-Da-d])\s*[\)\.\:]\s*(.+)', line)
        if m and not opt and (line.upper().startswith('Q') or re.match(r'^\d+\s*[\.\)]', line)):
            if cur:
                parsed.append(cur)
            cur = {'question': m.group(2).strip(), 'options': []}
        elif cur is not None and not cur['question'] and not opt:
            cur['question'] = line
        elif cur is not None and len(cur['options']) < 4:
            cur['options'].append(opt.group(2).strip() if opt else line)
        elif cur is not None:
            cur['question'] += " " + line
    if cur:
        parsed.append(cur)
    return [q for q in parsed if len(q['options']) == 4 and q['question']]

async def handle_text(update, context):
    uid = update.effective_user.id
    text = update.message.text.strip()
    if uid not in user_state:
        return
    state = user_state[uid]
    if state['step'] == 'edit_number':
        qid = state['edit_qid']
        if not text.isdigit() or not (1 <= int(text) <= len(quizzes[qid]['questions'])):
            await update.message.reply_text(f"Galat number! 1 se {len(quizzes[qid]['questions'])} ke beech ka number bhejo, jaise 50")
            return
        idx = int(text) - 1
        q = quizzes[qid]['questions'][idx]
        state['step'] = 'edit_answer'
        state['edit_index'] = idx
        kb = [[InlineKeyboardButton(f"{chr(65+i)}) {o}", callback_data=f"editans_{qid}_{idx}_{i}")]
              for i, o in enumerate(q['options'])]
        await update.message.reply_text(
            format_question(idx + 1, q) +
            f"\n\nAbhi sahi answer: {chr(65+q['correct'])})\nJo sahi hai uspe click karo 👇",
            reply_markup=InlineKeyboardMarkup(kb))
        return
    if state['step'] == 'title':
        state['title'] = text[:80]
        state['step'] = 'questions'
        await update.message.reply_text(
            f"✅ Naam set: {state['title']}\n\nAb questions bhejo is format me:\n\n"
            "Q1\nQuestion?\n\nA) Option\nB) Option\nC) Option\nD) Option\n\n"
            "20-20 karke bhejo, sab ho jaye to /done likho.")
        return
    if state['step'] == 'questions':
        got = parse_questions(text)
        state['questions'].extend(got)
        await update.message.reply_text(
            f"✅ {len(got)} question mile! Total {len(state['questions'])} ho gaye!\n"
            "Aur bhejo ya /done likho.")
        return
async def ask_answer(msg, state, edit=False):
    for i, q in enumerate(state['questions']):
        if 'correct' not in q:
            state['pending'] = i
            kb = [[InlineKeyboardButton(f"{chr(65+j)}) {o}", callback_data=f"setans_{j}")]
                  for j, o in enumerate(q['options'])]
            text = (format_question(i + 1, q) +
                    f"\n\n({i+1}/{len(state['questions'])}) - Sahi wale pe click karo!")
            if edit:
                await msg.edit_message_text(text, reply_markup=InlineKeyboardMarkup(kb))
            else:
                await msg.reply_text(text, reply_markup=InlineKeyboardMarkup(kb))
            return True
    return False

async def done(update, context):
    uid = update.effective_user.id
    if uid not in user_state or not user_state[uid].get('questions'):
        await update.message.reply_text("Pehle questions to bhejo! /newquiz likho.")
        return
    state = user_state[uid]
    state['step'] = 'answers'
    if await ask_answer(update.message, state):
        return
    await ask_time(update.message, state)

async def ask_time(msg, state, edit=False):
    state['step'] = 'time'
    kb = [[InlineKeyboardButton("10 sec", callback_data="time_10"),
           InlineKeyboardButton("15 sec", callback_data="time_15")],
          [InlineKeyboardButton("25 sec", callback_data="time_25"),
           InlineKeyboardButton("30 sec", callback_data="time_30")],
          [InlineKeyboardButton("1 min", callback_data="time_60")]]
    text = "⏰ Har question ke liye kitna time rakhu?"
    if edit:
        await msg.edit_message_text(text, reply_markup=InlineKeyboardMarkup(kb))
    else:
        await msg.reply_text(text, reply_markup=InlineKeyboardMarkup(kb))

async def callback(update, context):
    query = update.callback_query
    await query.answer()
    uid = query.from_user.id
    data = query.data
    if data.startswith("ready_") or data.startswith("startquiz_"):
        chat_id = query.message.chat.id
        quiz = active.get(chat_id)
        if not quiz or quiz.get('started'):
            return
        
        quiz['started'] = True
        try:
            await query.edit_message_text(f"🎯 {quiz['title']}\n▶️ Quiz shuru ho raha hai... 3...2...1... GO!")
        except Exception:
            pass
        await send_next(chat_id, context)
        return
    if data.startswith("setans_"):
        state = user_state.get(uid)
        if not state or state.get('step') != 'answers':
            return
        state['questions'][state['pending']]['correct'] = int(data.split('_')[1])
        if await ask_answer(query, state, edit=True):
            return
        await ask_time(query, state, edit=True)
        return
    if data.startswith("time_"):
        state = user_state.get(uid)
        if not state:
            return
        state['time'] = int(data.split('_')[1])
        state['step'] = 'shuffle'
        kb = [[InlineKeyboardButton("🔀 Shuffle All", callback_data="shuffle_on")],
              [InlineKeyboardButton("➡️ No Shuffle", callback_data="shuffle_off")]]
        await query.edit_message_text(f"⏰ Time: {state['time']} sec!\n\nShuffle karu?",
                                      reply_markup=InlineKeyboardMarkup(kb))
        return
    if data.startswith("shuffle_"):
        state = user_state.get(uid)
        if not state:
            return
        qs = []
        for q in state['questions']:
            opts = q['options'][:]
            correct_text = opts[q['correct']]
            if data == "shuffle_on":
                random.shuffle(opts)
            qs.append({'question': q['question'], 'options': opts,
                       'correct': opts.index(correct_text)})
        if data == "shuffle_on":
            random.shuffle(qs)
        nums = [int(k) for k in quizzes.keys() if k.isdigit()]
        qid = str(max(nums) + 1) if nums else "1"
        quizzes[qid] = {'title': state.get('title', 'Mera Quiz'), 'questions': qs,
                        'time': state.get('time', 25), 'owner': uid}
        save_quizzes()
        del user_state[uid]
        await query.edit_message_text(f"🎉 Quiz created!\n\n📌 {quizzes[qid]['title']}\n❓ {len(qs)} Questions")
        await send_card(context.bot, query.message.chat_id, qid)
        await send_backup(context.bot, query.message.chat_id)
        return
    if data.startswith("editquiz_"):
        qid = data.split('_')[1]
        if qid not in quizzes:
            await query.message.reply_text("Ye quiz ab nahi hai!")
            return
        user_state[uid] = {'step': 'edit_number', 'edit_qid': qid}
        await query.message.reply_text(
            f"✏️ Edit Quiz: {quizzes[qid]['title']}\n"
            f"Total {len(quizzes[qid]['questions'])} question hain.\n\n"
            "Kaun sa question theek karna hai? Number bhejo, jaise 50")
        return
    if data.startswith("editans_"):
        x, qid, idx, opt = data.split('_')
        idx, opt = int(idx), int(opt)
        quizzes[qid]['questions'][idx]['correct'] = opt
        user_state.pop(uid, None)
        await query.edit_message_text(f"✅ Q{idx+1} ka answer theek ho gaya! Sahi answer: {chr(65+opt)})")
        try:
            save_quizzes()
        except Exception as e:
            print("save error", e)
        await send_card(context.bot, query.message.chat_id, qid)
        try:
            await send_backup(context.bot, query.message.chat_id)
        except Exception as e:
            print("backup error", e)
            return    
    if data.startswith("sendch_"):
        qid = data.split('_')[1]
        channel = get_channel()
        if not channel:
            await query.message.reply_text("Pehle channel set karo: /setchannel @tumhara_channel")
            return
        try:
            ch_kb = InlineKeyboardMarkup([
            [InlineKeyboardButton(
                "Start this quiz",
                url=f"https://t.me/{BOT_USERNAME}?start=play_{qid}"
            )],
            [InlineKeyboardButton(
                "Start quiz in group",
                url=f"https://t.me/{BOT_USERNAME}?startgroup=play_{qid}"
            )],
            [InlineKeyboardButton(
                "Share quiz",
                url=f"https://t.me/share/url?url=https://t.me/{BOT_USERNAME}%3Fstart%3Dplay_{qid}"
            )]
        ])
            
            await context.bot.send_message(channel, card_text(qid), reply_markup=ch_kb)
            await query.message.reply_text("📢 Card channel pe bhej diya!")
        except Exception as e:
            await query.message.reply_text(f"Channel pe nahi gaya. Bot ko channel me admin banaya hai?\nError: {e}")
        return
async def myquizzes(update, context):
    if not quizzes:
        await update.message.reply_text("Koi quiz nahi hai! /newquiz likho.")
        return
    t = "📚 Tumhare Quizzes:\n\n"
    for i, (qid, q) in enumerate(quizzes.items(), 1):
        t += f"{i}. {q['title']} - {len(q['questions'])} Q - ID: {qid}\n"
    t += "\nEdit ke liye: /edit 1 2 B\nGroup me: /play <ID>\nCard ke liye: /publish <number>"
    await update.message.reply_text(t)

async def publish(update, context):
    if not context.args:
        await update.message.reply_text("Aise likho: /publish 1")
        return
    qid = resolve_id(context.args[0])
    if not qid:
        await update.message.reply_text("Quiz nahi mila! /myquizzes dekho.")
        return
    await send_card(context.bot, update.effective_chat.id, qid)

async def edit_cmd(update, context):
    if len(context.args) < 3:
        await update.message.reply_text("Aise likho: /edit 1 50 B\nMatlab Quiz 1, Q50, sahi answer B")
        return
    qid = resolve_id(context.args[0])
    if not qid or not context.args[1].isdigit():
        await update.message.reply_text("Galat likha hai! /myquizzes dekho.")
        return
    idx = int(context.args[1]) - 1
    letter = context.args[2].upper()
    if letter not in "ABCD" or not (0 <= idx < len(quizzes[qid]['questions'])):
        await update.message.reply_text("Question number ya answer galat hai!")
        return
    quizzes[qid]['questions'][idx]['correct'] = "ABCD".index(letter)
    save_quizzes()
    await update.message.reply_text(f"✅ Q{idx+1} ka answer {letter}) set ho gaya!")
    await send_card(context.bot, update.effective_chat.id, qid)

async def setchannel(update, context):
    if not context.args:
        await update.message.reply_text("Aise likho: /setchannel @tumhara_channel")
        return
    with open(CHANNEL_FILE, 'w', encoding='utf-8') as f:
        f.write(context.args[0])
    await update.message.reply_text(f"✅ Channel set ho gaya: {context.args[0]}\nBot ko channel me admin banana mat bhoolna!")

async def sendchannel(update, context):
    if not context.args:
        await update.message.reply_text("Aise likho: /sendchannel 1")
        return
    qid = resolve_id(context.args[0])
    channel = get_channel()
    if not qid:
        await update.message.reply_text("Quiz nahi mila! /myquizzes dekho.")
        return
    if not channel:
        await update.message.reply_text("Pehle /setchannel @tumhara_channel likho.")
        return
    try:
        await send_card(context.bot, channel, qid)
        await update.message.reply_text("📢 Card channel pe bhej diya!")
    except Exception as e:
        await update.message.reply_text(f"Channel pe nahi gaya. Bot admin hai channel me?\nError: {e}")

def format_time(sec):
    sec = float(sec)
    if sec < 60:
        return f"{sec:.1f} sec" if sec < 10 else f"{int(sec)} sec"
    return f"{int(sec//60)} min {int(sec%60)} sec"

async def play(update, context):
    chat_id = update.effective_chat.id
    if chat_id in active:
        await update.message.reply_text("Pehle wala quiz chal raha hai! /stop karke naya shuru karo.")
        return
    if not context.args:
        await update.message.reply_text("Kaun sa quiz? Aise likho: /play 1\nList ke liye /myquizzes")
        return
    qid = resolve_id(context.args[0])
    if not qid:
        await update.message.reply_text("Koi quiz nahi hai is ID ka! /myquizzes dekho.")
        return
    qd = quizzes[qid]
    active[chat_id] = {'qid': qid, 'title': qd['title'], 'questions': qd['questions'],
                       'time': qd.get('time', 25), 'index': 0, 'scores': {}, 'names': {},
                       'user_time': {}, 'poll_id': None, 'poll_msg_id': None,
                       'current_correct': None, 'current_start': None, 'task': None, 'ready': {}, 'started': False, 'answered_counts': {}, 'counted_users': set(), 'usernames': {}}
    kb = InlineKeyboardMarkup([[InlineKeyboardButton("I am ready!", callback_data=f"ready_{chat_id}")]])
    await update.message.reply_text(f"🎲 Get ready for the quiz '{qd['title']}'\n\n🖋️ {len(qd['questions'])} question{'s' if len(qd['questions'])!=1 else ''}\n⏱️ {qd.get('time',10)} seconds per question\n📰 Votes are visible to the quiz owner\n\n🏁 Press the button below when you are ready.\nSend /stop to stop it.", reply_markup=kb)

async def send_channel_promo(chat_id, context):
    """Send a polished channel promo; failures must never stop the quiz."""
    try:
        kb = InlineKeyboardMarkup([
            [InlineKeyboardButton("📢 VIEW CHANNEL", url=CHANNEL_LINK)]
        ])
        promo_text = (
            "🎓 GYAN YODDHA | DAILY QUIZ\n"
            "━━━━━━━━━━━━━━━━━━\n"
            "📚 Daily study material & important MCQs\n"
            "🧠 Practice • Revise • Improve\n"
            "🚀 Stay prepared for your next exam!\n\n"
            "Join our learning community 👇\n"
            + CHANNEL_LINK
        )
        await context.bot.send_message(
            chat_id,
            promo_text,
            reply_markup=kb
        )
    except Exception as e:
        print("Channel promo send fail:", e)

async def send_next(chat_id, context):
    quiz = active.get(chat_id)
    if not quiz:
        return
    if quiz['index'] >= len(quiz['questions']):
        total_questions = len(quiz['questions'])
        await finish(chat_id, context)
        if total_questions > 0 and total_questions % 25 == 0:
            await send_channel_promo(chat_id, context)
        return
    q = quiz['questions'][quiz['index']]
    quiz['current_correct'] = q['correct']
    quiz['current_start'] = time.time()
    opts = [f"{chr(65+i)}) {str(o).strip()}"[:100] for i, o in enumerate(q['options'])]
    poll_q = f"Q{quiz['index']+1}/{len(quiz['questions'])}\n{q['question']}\n"
    if len(poll_q) > 300:
        await context.bot.send_message(chat_id, format_question(quiz['index'] + 1, q))
        poll_q = f"Q{quiz['index']+1}/{len(quiz['questions'])}\nUpar wala question padho 👆\n"
    try:
        msg = await context.bot.send_poll(
            chat_id=chat_id, question=poll_q, options=opts, type='quiz',
            correct_option_id=q['correct'], is_anonymous=False, open_period=quiz['time'])
    except Exception as e:
        await context.bot.send_message(chat_id, f"⚠️ Q{quiz['index']+1} me error aaya: {e}\nAgla question bhej raha hu.")
        quiz['index'] += 1
        await send_next(chat_id, context)
        return
    quiz['poll_id'] = msg.poll.id
    quiz['poll_msg_id'] = msg.message_id
    quiz.setdefault('counted_users', set()).clear()
    quiz['task'] = asyncio.create_task(timer(chat_id, context, quiz['time'] + 2))

async def timer(chat_id, context, wait):
    try:
        await asyncio.sleep(wait)
    except asyncio.CancelledError:
        return
    quiz = active.get(chat_id)
    if not quiz:
        return
    try:
        await context.bot.stop_poll(chat_id, quiz['poll_msg_id'])
    except Exception:
        pass
    quiz['index'] += 1
    total_questions = len(quiz['questions'])
    if quiz['index'] > 0 and quiz['index'] % 25 == 0 and quiz['index'] < total_questions:
        await send_channel_promo(chat_id, context)
    await send_next(chat_id, context)

async def poll_answer(update, context):
    ans = update.poll_answer
    user = ans.user
    for chat_id, quiz in list(active.items()):
        if quiz.get('poll_id') == ans.poll_id:
            elapsed = time.time() - (quiz.get('current_start') or time.time())
            quiz['user_time'][user.id] = quiz['user_time'].get(user.id, 0) + elapsed
            quiz['names'][user.id] = ("@" + user.username) if user.username else (user.first_name or "Player")
            quiz.setdefault('usernames', {})[user.id] = user.username or ""
            counted = quiz.setdefault('counted_users', set())
            if user.id not in counted:
                quiz.setdefault('answered_counts', {})[user.id] = quiz.setdefault('answered_counts', {}).get(user.id, 0) + 1
                counted.add(user.id)
            if ans.option_ids and ans.option_ids[0] == quiz.get('current_correct'):
                quiz['scores'][user.id] = quiz['scores'].get(user.id, 0) + 1
            elif user.id not in quiz['scores']:
                quiz['scores'][user.id] = 0
            break
async def finish(chat_id, context):
    quiz = active.pop(chat_id, None)
    if not quiz:
        return
    task = quiz.get('task')
    if task and task is not asyncio.current_task():
        task.cancel()
    answered = min(quiz['index'] + 1, len(quiz['questions']))
    if quiz['index'] >= len(quiz['questions']):
        answered = len(quiz['questions'])
    scores, names, times = quiz['scores'], quiz['names'], quiz['user_time']
    try:
        for uid, questions_answered in quiz.get('answered_counts', {}).items():
            key = str(uid)
            record = users.setdefault(key, {"id": uid, "name": names.get(uid, "Student"), "username": ""})
            # Keep full display name and username for the global leaderboard.
            record["name"] = record.get("name") or names.get(uid, "Student")
            record["username"] = quiz.get("usernames", {}).get(uid, record.get("username", ""))
            stats = record.setdefault("stats", {"quizzes_played": 0, "questions_answered": 0, "correct_answers": 0, "history": []})
            correct = int(scores.get(uid, 0))
            stats["quizzes_played"] = int(stats.get("quizzes_played", 0)) + 1
            stats["questions_answered"] = int(stats.get("questions_answered", 0)) + int(questions_answered)
            stats["correct_answers"] = int(stats.get("correct_answers", 0)) + correct
            # Weekly and monthly totals are saved separately for period rankings.
            week_key, month_key = leaderboard_period_keys()
            period_store = record.setdefault("leaderboard_periods", {"weekly": {}, "monthly": {}})
            for bucket, period_key in (("weekly", week_key), ("monthly", month_key)):
                period = period_store.setdefault(bucket, {}).setdefault(
                    period_key, {"quizzes_played": 0, "questions_answered": 0, "correct_answers": 0})
                period["quizzes_played"] = int(period.get("quizzes_played", 0)) + 1
                period["questions_answered"] = int(period.get("questions_answered", 0)) + int(questions_answered)
                period["correct_answers"] = int(period.get("correct_answers", 0)) + correct
            history = stats.setdefault("history", [])
            history.append({"title": quiz.get("title", "Quiz"), "answered": int(questions_answered), "correct": correct,
                            "date": time.strftime("%Y-%m-%d", time.gmtime())})
            del history[:-10]
        if quiz.get('answered_counts'):
            save_users()
    except Exception as e:
        print("Student stats save fail:", e)
    text = f"🏁 The quiz \"{quiz['title']}\" has finished!\n\n{answered} questions answered\n\n"
    if scores:
        ranked = sorted(scores.items(), key=lambda x: (x[1], -times.get(x[0], 9999)), reverse=True)
        medals = ['🥇', '🥈', '🥉']
        for i, (uid, sc) in enumerate(ranked[:10]):
            mark = medals[i] if i < 3 else f"{i+1}."
            text += f"{mark} {names.get(uid, 'Player')} - {sc} ({format_time(times.get(uid, 0))})\n"
        text += "\n🎉 Congratulations to the winners!"
    else:
        text += "Kisi ne answer nahi diya."
    kb = InlineKeyboardMarkup([
       
        [InlineKeyboardButton("Share quiz", switch_inline_query=f"play_{quiz['qid']}")],
        
        
    ])
    if chat_id > 0:
        kb = InlineKeyboardMarkup([
            [InlineKeyboardButton("Start this quiz", url=f"https://t.me/{BOT_USERNAME}?start=play_{quiz['id']}")],
            [InlineKeyboardButton("Start quiz in group", url=f"https://t.me/{BOT_USERNAME}?start=group_play_{quiz['id']}")],
            [InlineKeyboardButton("Share quiz", switch_inline_query=f"play {quiz['id']}")],
            [InlineKeyboardButton("✏️ Edit quiz", callback_data=f"editquiz_{quiz['id']}")],
            [InlineKeyboardButton("📢 Send to channel", callback_data=f"sendch_{quiz['id']}")],
        ])
    await context.bot.send_message(chat_id, text, reply_markup=kb)
async def stop(update, context):
    chat_id = update.effective_chat.id
    quiz = active.get(chat_id)
    if not quiz:
        await update.message.reply_text("Koi quiz chal hi nahi raha!")
        return
    if quiz.get('task'):
        quiz['task'].cancel()
    try:
        await context.bot.stop_poll(chat_id, quiz['poll_msg_id'])
    except Exception:
        pass
    await finish(chat_id, context)

def main():
    asyncio.set_event_loop(asyncio.new_event_loop())
    app = ApplicationBuilder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("myid", myid))
    app.add_handler(CommandHandler("users", users_cmd))
    app.add_handler(CommandHandler("dashboard", dashboard))
    app.add_handler(CommandHandler("leaderboard", leaderboard))
    app.add_handler(CallbackQueryHandler(leaderboard_callback, pattern=r"^lb_(all|month|week)$"))
    app.add_handler(CommandHandler("newquiz", newquiz))
    app.add_handler(CommandHandler("done", done))
    app.add_handler(CommandHandler("myquizzes", myquizzes))
    app.add_handler(CommandHandler("play", play))
    app.add_handler(CommandHandler("stop", stop))
    app.add_handler(CommandHandler("publish", publish))
    app.add_handler(CommandHandler("edit", edit_cmd))
    app.add_handler(CommandHandler("setchannel", setchannel))
    app.add_handler(CommandHandler("sendchannel", sendchannel))
    app.add_handler(CallbackQueryHandler(callback))
    app.add_handler(PollAnswerHandler(poll_answer))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))
    print("Bot Started...")
    app.run_polling()

if __name__ == "__main__":
    main()            
