import os, json, time, threading, random, re
from flask import Flask
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, CallbackQueryHandler, PollAnswerHandler, ContextTypes, filters

TOKEN = os.environ.get("BOT_TOKEN")
QUIZ_FILE = "quizzes.json"

app_flask = Flask(_name_)
@app_flask.route('/')
def home():
    return "Bot is Live!", 200
def run_flask():
    port = int(os.environ.get("PORT", 10000))
    app_flask.run(host="0.0.0.0", port=port)
threading.Thread(target=run_flask, daemon=True).start()

def load_quizzes():
    if not os.path.exists(QUIZ_FILE): return {}
    try:
        with open(QUIZ_FILE,'r',encoding='utf-8') as f: return json.load(f)
    except: return {}
def save_quizzes():
    with open(QUIZ_FILE,'w',encoding='utf-8') as f: json.dump(quizzes,f,ensure_ascii=False,indent=2)

quizzes = load_quizzes()
user_state = {}
active_quizzes = {}

def format_time(sec):
    sec=float(sec)
    if sec<60:
        return f"{sec:.1f} sec" if sec<10 else f"{int(sec)} sec"
    return f"{int(sec//60)} min {int(sec%60)} sec"

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    # Card se aaya hai - /start play_<id> ya /startgroup play_<id>
    args = context.args
    if args and args[0].startswith("play_"):
        qid = args[0].replace("play_", "")
        # /play wala kaam yahi kar do
        context.args = [qid]
        await play(update, context)
        return
    await update.message.reply_text("Namaste! 🙏\n\n/newquiz - Naya quiz banao\n/myquizzes - Mere quizzes\n/play - Group me quiz khelo\n/publish - Channel ke liye Card banao\n/stop - Quiz roko + Final Result")

async def newquiz(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid=update.effective_user.id
    user_state[uid]={'step':'waiting_questions','title':'My Quiz','questions':[]}
    await update.message.reply_text("📝 Naya Quiz!\n\nFormat:\nQ1. Question?\nOption1\nOption2\nOption3\nOption4\n\nQ kitna bhi bada ho, chalega! 20-20 karke bhejo, fir /done likhna!")

async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid=update.effective_user.id
    text=update.message.text.strip()
    if uid not in user_state: return
    state=user_state[uid]
    if state['step'] in ['waiting_questions','choosing_answer']:
        lines=[l.strip() for l in text.split('\n') if l.strip()]
        parsed=[]; cur=None
        for line in lines:
            if re.match(r'^(?:Q|प्रश्न|Question)?\s*\.?\s*\d+\s*[\.\)]\s*.+', line, re.IGNORECASE) and not re.match(r'^[A-Da-d][\)\.\:]', line):
                if cur: parsed.append(cur)
                qtext=re.split(r'^\s*(?:Q|प्रश्न|Question)?\s*\.?\s*\d+\s*[\.\)]\s*', line, maxsplit=1, flags=re.IGNORECASE)[-1].strip()
                cur={'question':qtext,'options':[]}
            elif cur is not None and len(cur['options'])<4:
                clean=line
                if len(clean)>2 and clean[1] in [')','.',':'] and clean[0] in 'ABCDabcd':
                    clean=clean[2:].strip()
                cur['options'].append(clean)
            elif cur is None:
                cur={'question':line,'options':[]}
        if cur: parsed.append(cur)
        for q in parsed:
            if len(q['options'])==4:
                state['questions'].append(q)
        state['step']='waiting_questions'
        await update.message.reply_text(f"✅ {len(parsed)} question mile! Total {len(state['questions'])} ho gaye! Aur bhejo ya /done likho.")
        return

async def done(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid=update.effective_user.id
    if uid not in user_state or not user_state[uid]['questions']:
        await update.message.reply_text("Pehle questions to bhejo! /newquiz likho."); return
    state=user_state[uid]
    for i,q in enumerate(state['questions']):
        if 'correct' not in q:
            state['step']='choosing_answer'; state['pending_index']=i
            kb=[[InlineKeyboardButton(f"{opt}", callback_data=f"ans_{j}")] for j,opt in enumerate(q['options'])]
            await update.message.reply_text(f"Q{i+1}. {q['question']}\n\n({i+1}/{len(state['questions'])}) - Sahi wale pe click kar!", reply_markup=InlineKeyboardMarkup(kb))
            return
    state['step']='choosing_time'
    kb=[[InlineKeyboardButton("15 sec",callback_data="time_15")],[InlineKeyboardButton("25 sec",callback_data="time_25")],[InlineKeyboardButton("30 sec",callback_data="time_30")],[InlineKeyboardButton("60 sec",callback_data="time_60")]]
    await update.message.reply_text("⏰ Har question ke liye kitna time rakhu?", reply_markup=InlineKeyboardMarkup(kb))

async def answer_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query=update.callback_query; await query.answer()
    uid=query.from_user.id; data=query.data
    if data.startswith("ans_"):
        if uid not in user_state: return
        state=user_state[uid]
        if state['step']!='choosing_answer': return
        idx=int(data.split('_')[1]); state['questions'][state['pending_index']]['correct']=idx
        for i,q in enumerate(state['questions']):
            if 'correct' not in q:
                state['pending_index']=i
                kb=[[InlineKeyboardButton(f"{opt}",callback_data=f"ans_{j}")] for j,opt in enumerate(q['options'])]
                await query.edit_message_text(f"Q{i+1}. {q['question']}\n\n({i+1}/{len(state['questions'])}) - Sahi wale pe click kar!", reply_markup=InlineKeyboardMarkup(kb))
                return
        state['step']='waiting_questions'
        await query.edit_message_text(f"✅ Sabke answer ho gaye! Aur bhejo ya /done likho.")
        return
    if data.startswith("time_"):
        if uid not in user_state: return
        state=user_state[uid]; state['time']=int(data.split('_')[1])
        kb=[[InlineKeyboardButton("🔀 Shuffle ON",callback_data="shuffle_on")],[InlineKeyboardButton("➡️ Shuffle OFF",callback_data="shuffle_off")]]
        await query.edit_message_text(f"⏰ Time: {state['time']} sec!\n\nOptions shuffle karu?", reply_markup=InlineKeyboardMarkup(kb)); return
    if data.startswith("shuffle_"):
        if uid not in user_state: return
        state=user_state[uid]; shuffle=(data=="shuffle_on")
        qid=str(int(time.time())); final=[]
        for q in state['questions']:
            opts=q['options'][:]; ct=opts[q['correct']]
            if shuffle: random.shuffle(opts); nc=opts.index(ct)
            else: nc=q['correct']
            final.append({'question':q['question'],'options':opts,'correct':nc})
        quizzes[qid]={'title':state.get('title','My Quiz'),'questions':final,'time':state.get('time',25),'owner':uid,'created':time.time()}
        save_quizzes(); del user_state[uid]
        kb=[[InlineKeyboardButton("📤 Share quiz",switch_inline_query=quizzes[qid]['title'])],[InlineKeyboardButton("📊 Quiz stats",callback_data=f"stats_{qid}")]]
        await query.edit_message_text(f"🎉 Quiz Created!\n\n📌 {quizzes[qid]['title']}\n❓ {len(final)} Questions\n⏰ {quizzes[qid]['time']} sec / question\n\nGroup me ja ke /play {qid} likh ke khelo!", parse_mode='Markdown', reply_markup=InlineKeyboardMarkup(kb)); return

async def myquizzes(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid=update.effective_user.id
    my=[(k,v) for k,v in quizzes.items() if v.get('owner')==uid]
    if not my: await update.message.reply_text("Koi quiz nahi hai! /newquiz likho."); return
    t="📚 Tumhare Quizzes:\n\n"
    for i,(qid,q) in enumerate(my): t+=f"{i+1}. {q['title']} - {len(q['questions'])} Q - ID: {qid}\n"
    t+="\nGroup me: /play <ID>\nChannel Card ke liye: /publish <number>"
    await update.message.reply_text(t, parse_mode='Markdown')

async def play(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id=update.effective_chat.id; args=context.args
    if chat_id in active_quizzes: await update.message.reply_text("Pehle wala chal raha hai! /stop karke naya shuru karo."); return
    if not args:
        if not quizzes: await update.message.reply_text("Koi quiz nahi hai! /newquiz se banao."); return
        qid=list(quizzes.keys())[-1]
    else:
        qid=args[0]
        if qid not in quizzes:
            try: qid=list(quizzes.keys())[int(qid)-1]
            except: await update.message.reply_text("Quiz ID galat hai! /myquizzes dekho."); return
    qd=quizzes[qid]
    active_quizzes[chat_id]={'quiz_id':qid,'title':qd['title'],'questions':qd['questions'],'time':qd.get('time',25),'index':0,'scores':{},'names':{},'user_time':{},'start_time':time.time(),'total_answered':0,'current_correct':None,'poll_id':None,'poll_msg_id':None,'current_start':None}
    await update.message.reply_text(f"🎮 Quiz shuru ho raha hai: {qd['title']}\n{len(qd['questions'])} Questions - {qd.get('time',25)} sec har question!", parse_mode='Markdown')
    await send_next_question(chat_id, context)

async def send_next_question(chat_id, context):
    quiz=active_quizzes.get(chat_id)
    if not quiz: return
    if quiz['index']>=len(quiz['questions']):
        await send_final_results(chat_id, context, quiz)
        if chat_id in active_quizzes: del active_quizzes[chat_id]
        return
    q=quiz['questions'][quiz['index']]
    quiz['current_correct']=q['correct']; quiz['current_start']=time.time()
    full_q=q['question']; full_opts=q['options']
    safe_opts=[o[:95]+"..." if len(o)>95 else o for o in full_opts]
    if len(full_q)>250:
        await context.bot.send_message(chat_id=chat_id, text=f"Q{quiz['index']+1}. {full_q}\n\n👇 Neeche wale Poll me Answer do 👇")
        poll_q=f"Q{quiz['index']+1}. Upar wala Question padho 👆"
    else:
        poll_q=f"Q{quiz['index']+1}. {full_q}"
    msg=await context.bot.send_poll(chat_id=chat_id, question=poll_q, options=safe_opts, type='quiz', correct_option_id=q['correct'], is_anonymous=False, open_period=quiz['time'])
    quiz['poll_id']=msg.poll.id; quiz['poll_msg_id']=msg.message_id
    context.job_queue.run_once(lambda ctx: next_after_timer(ctx, chat_id), quiz['time']+2)

async def next_after_timer(context, chat_id):
    quiz=active_quizzes.get(chat_id)
    if not quiz: return
    try: await context.bot.stop_poll(chat_id, quiz.get('poll_msg_id'))
    except: pass
    quiz['total_answered']+=1; quiz['index']+=1
    await send_next_question(chat_id, context)

async def poll_answer(update: Update, context: ContextTypes.DEFAULT_TYPE):
    ans=update.poll_answer; user=ans.user
    for chat_id, quiz in active_quizzes.items():
        if quiz.get('poll_id')==ans.poll_id:
            elapsed=time.time()-quiz.get('current_start', time.time())
            quiz['user_time'][user.id]=quiz['user_time'].get(user.id,0)+elapsed
            quiz['names'][user.id]=user.first_name or user.username or "Player"
            if ans.option_ids and ans.option_ids[0]==quiz.get('current_correct'):
                quiz['scores'][user.id]=quiz['scores'].get(user.id,0)+1
            break

async def send_final_results(chat_id, context, quiz):
    scores=quiz.get('scores',{}); names=quiz.get('names',{}); user_time=quiz.get('user_time',{})
    quiz_name=quiz.get('title','Quiz'); total_q=quiz.get('total_answered', len(quiz.get('questions',[])))
    if not scores:
        await context.bot.send_message(chat_id, "Quiz khatam!\n\nKisi ne answer nahi diya."); return
    sorted_scores=sorted(scores.items(), key=lambda x: (x[1], -user_time.get(x[0],9999)), reverse=True)
    medals=["🥇","🥈","🥉"]
    text=f"🏁 The quiz \"{quiz_name}\" has finished!\n\n{total_q} questions answered\n\n"
    for i,(uid,sc) in enumerate(sorted_scores[:3]):
        name=names.get(uid,f"Player {i+1}"); t=format_time(user_time.get(uid,0))
        display=name if name.startswith("#") or " " in name else f"@{name}"
        text+=f"{medals[i]} {display} – {sc} ({t})\n"
    text+=f"\n🏆 Congratulations to the winners!"
    kb=[[InlineKeyboardButton("Share quiz", switch_inline_query=quiz_name)]]
    await context.bot.send_message(chat_id, text, reply_markup=InlineKeyboardMarkup(kb))

async def stop(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id=update.effective_chat.id
    if chat_id not in active_quizzes: await update.message.reply_text("Koi quiz chal hi nahi raha!"); return
    quiz=active_quizzes.pop(chat_id)
    try: await context.bot.stop_poll(chat_id, quiz.get('poll_msg_id'))
    except: pass
    await send_final_results(chat_id, context, quiz)

async def publish(update: Update, context: ContextTypes.DEFAULT_TYPE):
    # /publish 1 likhna - jo quiz channel pe dalna hai
    args = context.args
    if not args:
        await update.message.reply_text("Likho: /publish 1\n\n1 matlab pehla quiz, 2 matlab dusra quiz. /myquizzes me number dekho!")
        return
    qid = args[0]
    if qid not in quizzes:
        try:
            qid = list(quizzes.keys())[int(qid)-1]
        except:
            await update.message.reply_text("Galat ID! /myquizzes likh ke dekho.")
            return
    q = quizzes[qid]
    title = q['title']
    total = len(q['questions'])
    secs = q.get('time', 25)

    # NCERT jaisa Card
    text = f"🎲 Quiz '★✦ TOPIC : {title} ✦★'\n"
    text += f"Quiz by @One8QuizMasterBot\n"
    text += f"🖊️ {total} questions  •  ⏰ {secs} sec\n\n"
    text += f"Neeche wale button se khelo 👇"

    keyboard = [
        [InlineKeyboardButton("▶️ Start this quiz", url=f"https://t.me/One8QuizMasterBot?start=play_{qid}")],
        [InlineKeyboardButton("👥 Start quiz in group", url=f"https://t.me/One8QuizMasterBot?startgroup=play_{qid}")],
        [InlineKeyboardButton("📤 Share quiz", switch_inline_query=f"{title}")]
    ]
    await update.message.reply_text(text, reply_markup=InlineKeyboardMarkup(keyboard))

def main():
    app=ApplicationBuilder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("newquiz", newquiz))
    app.add_handler(CommandHandler("done", done))
    app.add_handler(CommandHandler("myquizzes", myquizzes))
    app.add_handler(CommandHandler("play", play))
    app.add_handler(CommandHandler("stop", stop))
    app.add_handler(CommandHandler("publish", publish))
    app.add_handler(CallbackQueryHandler(answer_callback))
    app.add_handler(PollAnswerHandler(poll_answer))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))
    print("Bot Started...")
    app.run_polling()

if _name=="main_":
    main()
