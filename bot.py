async def send_final_results(chat_id, context, quiz):
    scores = quiz.get('scores', {})
    names = quiz.get('names', {})
    user_time = quiz.get('user_time', {})  # har user ka total time
    quiz_name = quiz.get('title', 'Quiz')
    total_q = quiz.get('total_answered', len(quiz.get('questions', [])))

    if not scores:
        await context.bot.send_message(chat_id, "Quiz khatam!\n\nKisi ne answer nahi diya.")
        return

    # Score zyada = pehle, Score same ho to time kam wala pehle
    sorted_scores = sorted(scores.items(), key=lambda x: (x[1], -user_time.get(x[0], 9999)), reverse=True)

    def format_time(sec):
        if sec < 60:
            return f"{sec:.1f} sec" if sec < 10 else f"{int(sec)} sec"
        m = int(sec // 60)
        s = int(sec % 60)
        return f"{m} min {s} sec"

    medals = ["🥇", "🥈", "🥉"]
    text = f"🏁 The quiz \"{quiz_name}\" has finished!\n\n"
    text += f"{total_q} questions answered\n\n"

    for i, (user_id, score) in enumerate(sorted_scores[:3]):
        name = names.get(user_id, f"Player {i+1}")
        t = format_time(user_time.get(user_id, 0))
        # @username ho to @ laga do, warna naam hi
        display = f"@{name}" if not name.startswith("@") and " " not in name else name
        text += f"{medals[i]} {display} – {score} ({t})\n"

    text += f"\n🏆 Congratulations to the winners!"

    keyboard = [[InlineKeyboardButton("Share quiz", switch_inline_query=quiz_name)]]
    reply_markup = InlineKeyboardMarkup(keyboard)

    await context.bot.send_message(chat_id, text, reply_markup=reply_markup)
