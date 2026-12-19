import os, json, time, threading, random, re, asyncio
from flask import Flask
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, CallbackQueryHandler, PollAnswerHandler, ContextTypes, filters

TOKEN = os.environ.get("BOT_TOKEN")
QUIZ_FILE = os.environ.get("QUIZ_FILE", "quizzes.json")
CHANNEL_FILE = os.environ.get("CHANNEL_FILE", "channel.txt")

app_flask = Flask("bot")
@app_flask.route('/')
def home():
    return "Bot is Live!", 200
def run_flask():
    port = int(os.environ.get("PORT", 10000))
    app_flask.run(host="0.0.0.0", port=port)
threading.Thread(target=run_flask, daemon=True).start()

def load_quizzes():
    if not os.path.exists(QUIZ_FILE):
        return {}
    try:
        with open(QUIZ_FILE, 'r', encoding='utf-8') as f:
            data = json.load(f)
        if not isinstance(data, dict):
            return {}
        for quiz in data.values():
            if not isinstance(quiz, dict):
                continue
            fixed_questions = []
            for item in quiz.get("questions", []):
                if not isinstance(item, dict):
                    continue
                question = item.get("question", item.get("q", ""))
                options = item.get("options")
                old_opts = item.get("opts", [])
                if not options:
                    option_text = str(old_opts[0]) if old_opts else ""
                    options = re.findall(r"\(([A-D])\)\s*(.?)(?=\s\([A-D]\)\s*|$)", option_text)
                    options = [value.strip() for _, value in options]
                options = [str(x).strip() for x in (options or [])][:4]
                correct = item.get("correct")
                if correct is None:
                    answer_text = " ".join(str(x) for x in old_opts[1:])
                    match = re.search(r"उत्तर\s*[:：]?\s*\(([A-D])\)", answer_text, re.I)
                    if match:
                        correct = ord(match.group(1).upper()) - 65
                    else:
                        correct = item.get("answer", 0)
                try:
                    correct = int(correct)
                except (TypeError, ValueError):
                    correct = 0
                if len(options) == 4:
                    fixed_questions.append({"question": str(question), "options": options,
                                             "correct": correct if 0 <= correct < 4 else 0})
            if fixed_questions:
                quiz["questions"] = fixed_questions
                quiz.setdefault("time", 25)
        return data
    except Exception as e:
        print(f"Quiz file load error: {e}")
        return {}

def save_quizzes():
    with open(QUIZ_FILE, 'w', encoding='utf-8') as f:
        json.dump(quizzes, f, ensure_ascii=False, indent=2)

def get_channel():
    if os.path.exists(CHANNEL_FILE):
        with open(CHANNEL_FILE, 'r', encoding='utf-8') as f:
            return f.read().strip()
    return ""

def set_channel(cid):
    with open(CHANNEL_FILE, 'w', encoding='utf-8') as f:
        f.write(cid)

quizzes = load_quizzes()
user_state = {}
active_quizzes = {}
edit_state = {}
pending_quizzes = {}
def format_time(sec):
    sec = float(sec)
    if sec < 60:
        if sec < 10:
            return f"{sec:.1f} sec"
        return f"{int(sec)} sec"
    return f"{int(sec//60)} min {int(sec%60)} sec"


def make_publish_text(q):
    title = q.get("title", "My Quiz")
    total = len(q.get("questions", []))
    secs = format_time(q.get("time", 25))

    text = f"📦 Quiz • ❤️📚 [{title}] 📚❤️\n"
    text += f"📝 {total} questions • ⏳ {secs}\n"
    text += "\n🎯 Useful for All Competitive Exams"
    return text

def make_publish_kb(qid, title):
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("Start this quiz", url=f"https://t.me/One8QuizMasterBot?start=play_{qid}")],
        [InlineKeyboardButton("Start quiz in group", url=f"https://t.me/One8QuizMasterBot?startgroup=play_{qid}")],
        [InlineKeyboardButton("Share quiz", url=f"https://t.me/share/url?url=https%3A%2F%2Ft.me%2FOne8QuizMasterBot%3Fstart%3Dplay_{qid}")],
        [InlineKeyboardButton("✏️ Edit Quiz", callback_data=f"editquiz_{qid}")],
        [InlineKeyboardButton("📢 Send to channel", callback_data=f"sendchannel_{qid}")]
    ])
async def safe_stop_poll(context, chat_id, msg_id):
    if msg_id is None:
        return
    try:
        await context.bot.stop_poll(chat_id, msg_id)
    except Exception:
        pass

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    args = context.args
    if args and args[0].startswith("play_"):
        qid = args[0].replace("play_", "")
        context.args = [qid]
        await play(update, context)
        return
    await update.message.reply_text("Namaste! 🙏\n\n/newquiz - Naya quiz banao\n/title - Quiz ka naam badlo\n/edit - Kisi bhi Answer ko badlo\n/myquizzes - Mere quizzes\n/play - Group me quiz khelo\n/publish - Channel jaisa Card dekho\n/setchannel - Channel set karo\n/sendchannel - Bot se Channel pe bhejo\n/stop - Quiz roko + Final Result")

async def newquiz(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    user_state[uid] = {'step': 'waiting_questions', 'title': 'My Quiz', 'questions': []}
    await update.message.reply_text("📝 Naya Quiz!\n\nNaam ke liye: /title BIOLOGY BLOOD\n\nFir Questions bhejo:\nQ1. Question?\nOption1\nOption2\nOption3\nOption4\n\nFir Answer Key bhejo, aise:\nQ1-B\nQ2-A\nQ3-C\n\nYa /done likh ke Button se Answer do!")

async def title_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    if uid not in user_state:
        await update.message.reply_text("Pehle /newquiz likho, fir /title likhna!")
        return
    if not context.args:
        await update.message.reply_text("Likho: /title SCIENCE QUIZ")
        return
    t = " ".join(context.args)
    user_state[uid]['title'] = t
    await update.message.reply_text(f"✅ Quiz ka naam ho gaya: {t}\n\nAb Questions bhejo!")

async def edit_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    args = context.args
    if len(args) >= 3:
        try:
            qnum = int(args[0])
            ques_num = int(args[1])
            letter = args[2].upper()
            if letter not in ['A', 'B', 'C', 'D']:
                await update.message.reply_text("Letter A/B/C/D me se likho! Jaise: /edit 1 2 B")
                return
            qid = list(quizzes.keys())[qnum - 1]
            q = quizzes[qid]
            if not (1 <= ques_num <= len(q['questions'])):
                await update.message.reply_text(f"Q{ques_num} hai hi nahi! Is quiz me {len(q['questions'])} Q hai!")
                return
            old = q['questions'][ques_num - 1]['options'][q['questions'][ques_num - 1]['correct']]
            new_idx = ord(letter) - 65
            q['questions'][ques_num - 1]['correct'] = new_idx
            save_quizzes()
            new = q['questions'][ques_num - 1]['options'][new_idx]
            await update.message.reply_text(f"✅ Ho gaya! Edit Done!\n\nQuiz: {q['title']}\nQ{ques_num}. {q['questions'][ques_num - 1]['question']}\n\nPehle Sahi tha: {old}\nAb Sahi hai: {new} ({letter})")
            return
        except Exception:
            await update.message.reply_text("Galat likha! Sahi tarika:\n/edit 1 2 B")
            return
    if len(args) >= 1:
        try:
            qnum = int(args[0])
            qid = list(quizzes.keys())[qnum - 1]
            edit_state[uid] = {'qid': qid, 'step': 'wait_qnum'}
            q = quizzes[qid]
            await update.message.reply_text(f"✏️ Edit: {q['title']} ({len(q['questions'])} Q)\n\nKaunsa Question badalna hai? Sirf number bhejo!\nJaise: 2 (matlab Q2)")
            return
        except Exception:
            await update.message.reply_text("Galat! Likho: /edit 1")
            return
    await update.message.reply_text("✏️ Edit kaise kare?\n\nFast wala:\n/edit 1 2 B\nMatlab Quiz 1, Q2 ka Answer B kar do!\n\nAaram se wala:\n/edit 1\nFir Q number bhejo, fir Button se Answer chun lo!")

async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    text = update.message.text.strip()
    if uid in edit_state and edit_state[uid].get('step') == 'wait_qnum':
        if text.isdigit():
            qnum = int(text)
            qid = edit_state[uid]['qid']
            q = quizzes[qid]
            if not (1 <= qnum <= len(q['questions'])):
                await update.message.reply_text(f"Q{qnum} hai hi nahi! 1 se {len(q['questions'])} tak bhejo!")
                return
            edit_state[uid]['qnum'] = qnum
            edit_state[uid]['step'] = 'wait_ans'
            qq = q['questions'][qnum - 1]
            cur = qq['options'][qq['correct']]
            kb = [[InlineKeyboardButton(f"{opt}", callback_data=f"editans_{j}")] for j, opt in enumerate(qq['options'])]
            await update.message.reply_text(f"Q{qnum}. {qq['question']}\n\nAbhi Sahi hai: {cur}\n\nNaya Sahi wala chun lo 👇", reply_markup=InlineKeyboardMarkup(kb))
            return
    if uid not in user_state:
        return
    state = user_state[uid]
    ans_matches = re.findall(r'Q\s*(\d+)\s*[-:]\s*([A-Da-d])', text)
    if ans_matches and state.get('questions'):
        fixed = 0
        for qnum, letter in ans_matches:
            idx = int(qnum) - 1
            if 0 <= idx < len(state['questions']):
                state['questions'][idx]['correct'] = ord(letter.upper()) - 65
                fixed += 1
        left = sum(1 for q in state['questions'] if 'correct' not in q)
        await update.message.reply_text(f"✅ Answer Key mil gayi! {fixed} Answer set ho gaye!\nBache hue: {left}\n\nAb /done likh do!")
        return
    if state['step'] in ['waiting_questions', 'choosing_answer']:
        lines = [l.strip() for l in text.split('\n') if l.strip()]
        parsed = []
        cur = None
        for line in lines:
            if re.match(r'^Q\s*\d+\s*[-:]\s*[A-Da-d]\s*$', line):
                continue
            if re.match(r'^(?:Q|प्रश्न|Question)?\s*\.?\s*\d+\s*[\.\)]\s*.+', line, re.IGNORECASE) and not re.match(r'^[A-Da-d][\)\.\:]', line):
                if cur:
                    parsed.append(cur)
                qtext = re.split(r'^\s*(?:Q|प्रश्न|Question)?\s*\.?\s*\d+\s*[\.\)]\s*', line, maxsplit=1, flags=re.IGNORECASE)[-1].strip()
                cur = {'question': qtext, 'options': []}
            elif cur is not None and len(cur['options']) < 4:
                clean = line
                if len(clean) > 2 and clean[1] in [')', '.', ':'] and clean[0] in 'ABCDabcd':
                    clean = clean[2:].strip()
                cur['options'].append(clean)
            elif cur is None:
                cur = {'question': line, 'options': []}
        if cur:
            parsed.append(cur)
        for q in parsed:
            if len(q['options']) == 4:
                state['questions'].append(q)
        state['step'] = 'waiting_questions'
        await update.message.reply_text(f"✅ {len(parsed)} question mile! Total {len(state['questions'])} ho gaye!\n\nAb Answer Key bhejo aise:\nQ1-B\nQ2-A\nQ3-C\nYa /done likh ke Button se Answer do!")
        return

async def done(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    if uid not in user_state or not user_state[uid]['questions']:
        await update.message.reply_text("Pehle questions to bhejo! /newquiz likho.")
        return
    state = user_state[uid]
    for i, q in enumerate(state['questions']):
        if 'correct' not in q:
            state['step'] = 'choosing_answer'
            state['pending_index'] = i
            kb = [[InlineKeyboardButton(f"{opt}", callback_data=f"ans_{j}")] for j, opt in enumerate(q['options'])]
            await update.message.reply_text(f"Q{i+1}. {q['question']}\n\n({i+1}/{len(state['questions'])}) - Sahi wale pe click kar!", reply_markup=InlineKeyboardMarkup(kb))
            return
    verify = "✅ Sab Answer set hai! Check kar lo:\n\n"
    for i, q in enumerate(state['questions'][:5]):
        correct_opt = q['options'][q['correct']]
        verify += f"Q{i+1} - Sahi: {correct_opt}\n"
    if len(state['questions']) > 5:
        verify += f"... aur {len(state['questions'])-5} aur!\n"
    verify += "\nGalat lage to /done ke baad bhi /edit se badal sakte ho!"
    await update.message.reply_text(verify)
    state['step'] = 'choosing_time'
    kb = [[InlineKeyboardButton("15 sec", callback_data="time_15")], [InlineKeyboardButton("25 sec", callback_data="time_25")], [InlineKeyboardButton("30 sec", callback_data="time_30")], [InlineKeyboardButton("60 sec", callback_data="time_60")]]
    await update.message.reply_text("⏰ Har question ke liye kitna time rakhu?", reply_markup=kb)

async def answer_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    uid = query.from_user.id
    data = query.data

    if data.startswith("ready_"):
        qid = data.split("_", 1)[1]
        chat_id = query.message.chat_id
        if pending_quizzes.get(chat_id) != qid:
            await query.answer("यह Ready बटन अब सक्रिय नहीं है।", show_alert=True)
            return
        if qid not in quizzes:
            pending_quizzes.pop(chat_id, None)
            await query.answer("Quiz नहीं मिला!", show_alert=True)
            return
        if chat_id in active_quizzes:
            await query.answer("एक Quiz पहले से चल रहा है।", show_alert=True)
            return
        qd = quizzes[qid]
        pending_quizzes.pop(chat_id, None)
        active_quizzes[chat_id] = {
            'quiz_id': qid, 'title': qd['title'], 'questions': qd['questions'],
            'time': qd.get('time', 25), 'index': 0, 'scores': {}, 'names': {},
            'user_time': {}, 'start_time': time.time(), 'total_answered': 0,
            'current_correct': None, 'poll_id': None, 'poll_msg_id': None,
            'current_start': None
        }
        await query.answer("Quiz शुरू हो गया!")
        await query.edit_message_text(
            f"🚀 {qd['title']} शुरू हो गया!\n"
            f"एक-एक करके सवाल आएँगे। हर सवाल के लिए {qd.get('time', 25)} सेकंड हैं।"
        )
        await send_next_question(chat_id, context)
        return

    if data.startswith("editquiz_"):
        qid = data.replace("editquiz_", "", 1)
        if qid not in quizzes:
            await query.answer("Quiz nahi mila!", show_alert=True)
            return
        await query.answer()
        await query.message.reply_text(f"✏️ Quiz edit karne ke liye:\n/edit {list(quizzes.keys()).index(qid)+1}")
        return

    if data.startswith("sendchannel_"):
        qid = data.replace("sendchannel_", "", 1)
        if qid not in quizzes:
            await query.answer("Quiz nahi mila!", show_alert=True)
            return
        cid = get_channel()
        if not cid:
            await query.answer("Pehle /setchannel karo!", show_alert=True)
            return
        try:
            q = quizzes[qid]
            await context.bot.send_message(chat_id=cid, text=make_publish_text(q), reply_markup=make_publish_kb(qid, q['title']))
            await query.answer("Channel par bhej diya!")
        except Exception as e:
            await query.answer(f"Error: {e}", show_alert=True)
        return

    if data.startswith("editans_"):
        if uid not in edit_state:
            await query.answer("Edit session nahi mili!", show_alert=True)
            return
        st = edit_state[uid]
        q = quizzes[st['qid']]['questions'][st['qnum'] - 1]
        new_idx = int(data.replace("editans_", ""))
        old = q['correct']
        q['correct'] = new_idx
        save_quizzes()
        del edit_state[uid]
        await query.edit_message_text(f"✅ Answer badal diya!\nPehle: {q['options'][old]}\nAb: {q['options'][new_idx]}")
        return

    if data.startswith("ans_"):
        if uid not in user_state:
            await query.answer()
            return
        st = user_state[uid]
        if st.get('step') != 'choosing_answer':
            await query.answer()
            return
        idx = st['pending_index']
        st['questions'][idx]['correct'] = int(data.replace("ans_", ""))
        await query.answer("Answer set!")
        await query.edit_message_text(f"Q{idx+1} ka Answer set ho gaya!")
        st['step'] = 'waiting_questions'
        return

    if data.startswith("time_"):
        if uid not in user_state:
            await query.answer()
            return
        st = user_state[uid]
        st['time'] = int(data.replace("time_", ""))
        await query.answer(f"{st['time']} sec set!")
        shuffle_kb = InlineKeyboardMarkup([
            [InlineKeyboardButton("Shuffle ON", callback_data="shuffle_on")],
            [InlineKeyboardButton("Shuffle OFF", callback_data="shuffle_off")]
        ])
        await query.edit_message_text(f"⏰ {st['time']} sec per question set!")
        await query.message.reply_text("Questions ke options shuffle karne hain?", reply_markup=shuffle_kb)
        return

    if data.startswith("shuffle_"):
        if uid not in user_state:
            await query.answer()
            return
        st = user_state[uid]
        shuffle = data == "shuffle_on"
        qid = str(int(time.time()))
        final = []
        for q in st['questions']:
            opts = q['options'][:]
            ct = opts[q['correct']]
            if shuffle:
                random.shuffle(opts)
                nc = opts.index(ct)
            else:
                nc = q['correct']
            final.append({'question': q['question'], 'options': opts, 'correct': nc})
        quizzes[qid] = {'title': st.get('title', 'My Quiz'), 'questions': final, 'time': st.get('time', 25), 'owner': uid, 'created': time.time()}
        save_quizzes()
        del user_state[uid]
        kb = make_publish_kb(qid, quizzes[qid]['title'])
        await query.edit_message_text(f"🎉 Quiz Created!\n\n📌 {quizzes[qid]['title']}\n❓ {len(final)} Questions\n⏰ {quizzes[qid]['time']} sec / question\n\nKoi Answer galat lage to /edit likh ke badal dena!\\nGroup me ja ke /play {qid} likh ke khelo!", parse_mode='Markdown', reply_markup=kb)
        return

# PART 1: 300 lines khatam
async def setchannel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text("Likho: /setchannel @GyanYoddhaquiz")
        return

    cid = " ".join(context.args).strip()
    set_channel(cid)
    await update.message.reply_text(
        f"✅ Channel set ho gaya: {cid}\n\n"
        "Ab Quiz Card ke Send to channel button se quiz bhej sakte ho!"
    )

async def sendchannel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    cid = get_channel()
    if not cid:
        await update.message.reply_text("Pehle /setchannel @GyanYoddhaquiz likho!")
        return
    if not context.args:
        await update.message.reply_text("Likho: /sendchannel 1")
        return
    qid = context.args[0]
    if qid not in quizzes:
        try:
            qid = list(quizzes.keys())[int(qid) - 1]
        except Exception:
            await update.message.reply_text("Galat ID! /myquizzes dekho.")
            return
    q = quizzes[qid]
    try:
        await context.bot.send_message(chat_id=cid, text=make_publish_text(q), reply_markup=make_publish_kb(qid, q['title']))
        await update.message.reply_text(f"✅ Bhej diya Channel pe! {cid} me ja ke check karo!")
    except Exception as e:
        await update.message.reply_text(f"❌ Nahi bheja gaya! Bot ko Channel me Admin banaya hai? Error: {e}")

async def myquizzes(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    my = [(k, v) for k, v in quizzes.items() if v.get('owner') in (None, uid)]
    if not my:
        await update.message.reply_text("Koi quiz nahi hai! /newquiz likho.")
        return
    t = "📚 Tumhare Quizzes:\n\n"
    for i, (qid, q) in enumerate(my):
        t += f"{i+1}. {q['title']} - {len(q['questions'])} Q - ID: {qid}\n"
    t += "\nEdit ke liye: /edit 1 2 B\nGroup me: /play <ID>\nCard ke liye: /publish <number>"
    await update.message.reply_text(t, parse_mode='Markdown')

async def play(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    args = context.args
    if chat_id in active_quizzes:
        await update.message.reply_text("Pehle wala quiz chal raha hai! Naya shuru karne ke liye /stop likho.")
        return
    if not args:
        if not quizzes:
            await update.message.reply_text("Koi quiz nahi hai! /newquiz se banao.")
            return
        qid = list(quizzes.keys())[-1]
    else:
        qid = args[0]
        if qid not in quizzes:
            try:
                qid = list(quizzes.keys())[int(qid) - 1]
            except Exception:
                await update.message.reply_text("Quiz ID galat hai! /myquizzes dekho.")
                return
    qd = quizzes[qid]
    if not qd.get("questions"):
        await update.message.reply_text("Is quiz me questions nahi mile. Quiz data check karna hoga.")
        return
    pending_quizzes[chat_id] = qid
    kb = InlineKeyboardMarkup([[InlineKeyboardButton("✅ I am ready!", callback_data=f"ready_{qid}")]])
    await update.message.reply_text(
        f"📚 Quiz: {qd['title']}\n"
        f"❓ कुल सवाल: {len(qd['questions'])}\n"
        f"⏱️ हर सवाल का समय: {qd.get('time', 25)} सेकंड\n\n"
        "शुरू करने के लिए नीचे Ready दबाएँ।",
        reply_markup=kb
    )

async def send_next_question(chat_id, context):
    quiz = active_quizzes.get(chat_id)
    if not quiz:
        return
    if quiz['index'] >= len(quiz['questions']):
        await send_final_results(chat_id, context, quiz)
        active_quizzes.pop(chat_id, None)
        return

    q = quiz['questions'][quiz['index']]

    # Kharab options saaf karo
    opts = [str(o).strip()[:95] for o in q['options']]
    if len(opts) != 4 or any(not o for o in opts) or len(set(opts)) != 4:
        print(f"Bad question skip kiya Q{quiz['index']+1}: {q}")
        quiz['index'] += 1
        await send_next_question(chat_id, context)
        return

    quiz['current_correct'] = q['correct']
    quiz['current_start'] = time.time()
    full_q = str(q['question']).strip()

    try:
        if len(full_q) > 250:
            await context.bot.send_message(chat_id=chat_id, text=f"Q{quiz['index']+1}. {full_q}\n\n👇 Neeche wale Poll me Answer do 👇")
            poll_q = f"Q{quiz['index']+1}. Upar wala Question padho 👆"
        else:
            poll_q = f"Q{quiz['index']+1}. {full_q}"

        msg = await context.bot.send_poll(
            chat_id=chat_id, question=poll_q[:300], options=opts,
            type='quiz', correct_option_id=q['correct'],
            is_anonymous=False, open_period=quiz['time']
        )
    except Exception as e:
        print(f"Poll error Q{quiz['index']+1}: {e}")
        await context.bot.send_message(chat_id, f"⚠️ Q{quiz['index']+1} me error aaya, skip kar raha hu.\nError: {e}")
        quiz['index'] += 1
        await send_next_question(chat_id, context)
        return

    quiz['poll_id'] = msg.poll.id
    quiz['poll_msg_id'] = msg.message_id
    current_index = quiz['index']
    asyncio.create_task(timer_task(context, chat_id, current_index))

async def timer_task(context, chat_id, index):
    quiz = active_quizzes.get(chat_id)
    if not quiz:
        return
    await asyncio.sleep(quiz['time'] + 2)
    quiz = active_quizzes.get(chat_id)
    if not quiz or quiz['index'] != index:
        return
    await safe_stop_poll(context, chat_id, quiz.get('poll_msg_id'))
    quiz['total_answered'] += 1
    quiz['index'] += 1
    await send_next_question(chat_id, context)

async def poll_answer(update: Update, context: ContextTypes.DEFAULT_TYPE):
    ans = update.poll_answer
    user = ans.user
    for chat_id, quiz in active_quizzes.items():
        if quiz.get('poll_id') == ans.poll_id:
            elapsed = time.time() - quiz.get('current_start', time.time())
            quiz['user_time'][user.id] = quiz['user_time'].get(user.id, 0) + elapsed
            quiz['names'][user.id] = user.first_name or user.username or "Player"
            if ans.option_ids and ans.option_ids[0] == quiz.get('current_correct'):
                quiz['scores'][user.id] = quiz['scores'].get(user.id, 0) + 1
            break

async def send_final_results(chat_id, context, quiz):
    scores = quiz.get('scores', {})
    names = quiz.get('names', {})
    user_time = quiz.get('user_time', {})
    quiz_name = quiz.get('title', 'Quiz')
    total_q = quiz.get('total_answered', len(quiz.get('questions', [])))
    if not scores:
        await context.bot.send_message(chat_id, "Quiz khatam!\n\nKisi ne answer nahi diya.")
        return
    sorted_scores = sorted(scores.items(), key=lambda x: (x[1], -user_time.get(x[0], 9999)), reverse=True)
    medals = ["🥇", "🥈", "🥉"]
    text = f"🏁 The quiz \"{quiz_name}\" has finished!\n\n{total_q} questions answered\n\n"
    for i, (uid, sc) in enumerate(sorted_scores[:3]):
        name = names.get(uid, f"Player {i+1}")
        t = format_time(user_time.get(uid, 0))
        display = name if name.startswith("#") or " " in name else f"@{name}"
        text += f"{medals[i]} {display} – {sc} ({t})\n"
    text += "\n🏆 Congratulations to the winners!"
    kb = [[InlineKeyboardButton("Share quiz", switch_inline_query=quiz_name)]]
    await context.bot.send_message(chat_id, text, reply_markup=InlineKeyboardMarkup(kb))

async def stop(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    if chat_id not in active_quizzes:
        await update.message.reply_text("Koi quiz chal hi nahi raha!")
        return
    quiz = active_quizzes.pop(chat_id)
    await safe_stop_poll(context, chat_id, quiz.get('poll_msg_id'))
    await send_final_results(chat_id, context, quiz)

async def publish(update: Update, context: ContextTypes.DEFAULT_TYPE):
    args = context.args
    if not args:
        await update.message.reply_text("Likho: /publish 1")
        return
    qid = args[0]
    if qid not in quizzes:
        try:
            qid = list(quizzes.keys())[int(qid) - 1]
        except Exception:
            await update.message.reply_text("Galat ID! /myquizzes likh ke dekho.")
            return
    q = quizzes[qid]
    await update.message.reply_text(make_publish_text(q), reply_markup=make_publish_kb(qid, q['title']))

def main():
    asyncio.set_event_loop(asyncio.new_event_loop())
    app = ApplicationBuilder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("newquiz", newquiz))
    app.add_handler(CommandHandler("title", title_cmd))
    app.add_handler(CommandHandler("edit", edit_cmd))
    app.add_handler(CommandHandler("done", done))
    app.add_handler(CommandHandler("myquizzes", myquizzes))
    app.add_handler(CommandHandler("play", play))
    app.add_handler(CommandHandler("stop", stop))
    app.add_handler(CommandHandler("publish", publish))
    app.add_handler(CommandHandler("setchannel", setchannel))
    app.add_handler(CommandHandler("sendchannel", sendchannel))

    app.add_handler(CallbackQueryHandler(answer_callback))
    app.add_handler(PollAnswerHandler(poll_answer))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))
    print("Bot Started...")
    app.run_polling()

main()
