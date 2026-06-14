import os
import re
import datetime
import anthropic
from telegram import Update, ReplyKeyboardMarkup
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes

TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN", "")
ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY", "")

client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)

expenses_db = {}

SYSTEM_PROMPT = """Ты суперагент Орион — персональный AI-помощник в Telegram.
ВСЕГДА отвечай ТОЛЬКО на русском языке.
Ты умеешь:
1. Отвечать на любые вопросы
2. Рассказывать погоду по названию города
3. Помогать вызвать такси через Яндекс Такси / InDriver
4. Генерировать бизнес-идеи (минимум 5 штук с описанием и бюджетом)
5. Помогать создавать Telegram Mini Apps и мобильные приложения
6. Давать советы по любым темам
Отвечай подробно. Используй эмодзи. Форматируй с абзацами."""

def main_keyboard():
    return ReplyKeyboardMarkup([
        ["🌤 Погода", "🚕 Такси"],
        ["💡 Бизнес-идеи", "📱 Создать приложение"],
        ["💰 Мои расходы", "❓ Помощь"]
    ], resize_keyboard=True)

def get_user_expenses(user_id):
    today = datetime.date.today().isoformat()
    if user_id not in expenses_db or expenses_db[user_id]["date"] != today:
        expenses_db[user_id] = {"date": today, "items": [], "total": 0}
    return expenses_db[user_id]

def add_expense(user_id, description, amount, currency="тенге"):
    data = get_user_expenses(user_id)
    now = datetime.datetime.now().strftime("%H:%M")
    data["items"].append({"desc": description, "amount": amount, "currency": currency, "time": now})
    data["total"] += amount
    return data["total"]

def parse_expense(text):
    text = re.sub(r'(орион\s+)?запиши\s*', '', text.lower()).strip()
    m = re.search(r'(\d[\d\s]*(?:[,.]\d+)?)\s*(тенге|рублей|рубль|руб|тг|₽)?', text)
    if not m:
        return None
    amount = float(m.group(1).replace(' ', '').replace(',', '.'))
    currency = m.group(2) or 'тенге'
    desc = text.replace(m.group(0), '').strip().strip('.,- ') or 'расход'
    return amount, currency, desc

def ask_claude(prompt, extra=""):
    system = SYSTEM_PROMPT + ("\n" + extra if extra else "")
    msg = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=1024,
        system=system,
        messages=[{"role": "user", "content": prompt}]
    )
    return msg.content[0].text

async def start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    name = update.effective_user.first_name or "друг"
    await update.message.reply_text(
        f"👋 Привет, {name}\\! Я *Орион* — твой суперагент\\!\n\n"
        "Я умею:\n"
        "🌤 Рассказывать погоду\n"
        "🚕 Помогать с такси\n"
        "💡 Придумывать бизнес\\-идеи\n"
        "📱 Создавать приложения\n"
        "💰 Вести учёт расходов\n"
        "🤖 Отвечать на любые вопросы\n\n"
        "Просто напиши или выбери кнопку\\!",
        parse_mode="MarkdownV2",
        reply_markup=main_keyboard()
    )

async def handle(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    text = update.message.text.strip()
    uid = update.effective_user.id
    lo = text.lower()

    if text == "🌤 Погода":
        await update.message.reply_text("🌤 Напиши город, например: *погода Алматы*", parse_mode="Markdown")
        return

    if text == "🚕 Такси":
        msg = await update.message.reply_text("🚕 Подбираю информацию...")
        reply = ask_claude("Расскажи как вызвать такси через Яндекс Такси и InDriver в Казахстане. Пошаговая инструкция.")
        await msg.edit_text("🚕 " + reply, reply_markup=main_keyboard())
        return

    if text == "💡 Бизнес-идеи":
        await update.message.reply_text("💡 Напиши тему, например: *бизнес-идеи для Алматы*", parse_mode="Markdown")
        return

    if text == "📱 Создать приложение":
        await update.message.reply_text("📱 Опиши приложение, например: *Telegram бот для доставки еды*", parse_mode="Markdown")
        return

    if text == "💰 Мои расходы":
        data = get_user_expenses(uid)
        if not data["items"]:
            await update.message.reply_text(
                "💰 Сегодня расходов нет!\n\nЧтобы записать:\n*запиши 1200 тенге сигарета*",
                parse_mode="Markdown", reply_markup=main_keyboard()
            )
        else:
            lines = "💰 *Расходы за сегодня:*\n\n"
            for i, e in enumerate(data["items"], 1):
                lines += f"{i}. {e['time']} — {e['desc']}: *{e['amount']} {e['currency']}*\n"
            lines += f"\n💵 *Итого: {data['total']} тенге*"
            await update.message.reply_text(lines, parse_mode="Markdown", reply_markup=main_keyboard())
        return

    if text == "❓ Помощь":
        await update.message.reply_text(
            "🤖 *Команды Ориона:*\n\n"
            "💬 Просто напиши любой вопрос\n\n"
            "💰 *Учёт расходов:*\n"
            "`запиши 1200 тенге сигарета`\n"
            "`запиши 5000 тенге продукты`\n"
            "`мои расходы` — список\n\n"
            "🌤 *Погода:*\n"
            "`погода Алматы`\n\n"
            "💡 *Бизнес:*\n"
            "`бизнес-идеи для кафе`\n\n"
            "📱 *Приложения:*\n"
            "`создай telegram бот для кафе`",
            parse_mode="Markdown", reply_markup=main_keyboard()
        )
        return

    # Запись расхода
    if 'запиши' in lo:
        parsed = parse_expense(text)
        if parsed:
            amount, currency, desc = parsed
            total = add_expense(uid, desc, amount, currency)
            await update.message.reply_text(
                f"✅ Записал!\n\n📝 *{desc}* — {amount} {currency}\n💵 Итого за день: *{total} {currency}*",
                parse_mode="Markdown", reply_markup=main_keyboard()
            )
        else:
            await update.message.reply_text(
                "❌ Не понял сумму. Напиши так:\n*запиши 1200 тенге сигарета*",
                parse_mode="Markdown"
            )
        return

    # Показ расходов
    if any(w in lo for w in ['расходы', 'потратил', 'итого за день', 'сколько потратил']):
        data = get_user_expenses(uid)
        if not data["items"]:
            await update.message.reply_text("💰 Сегодня расходов нет!", reply_markup=main_keyboard())
        else:
            lines = "💰 *Расходы за сегодня:*\n\n"
            for i, e in enumerate(data["items"], 1):
                lines += f"{i}. {e['time']} — {e['desc']}: *{e['amount']} {e['currency']}*\n"
            lines += f"\n💵 *Итого: {data['total']} тенге*"
            await update.message.reply_text(lines, parse_mode="Markdown", reply_markup=main_keyboard())
        return

    # Claude отвечает
    msg = await update.message.reply_text("🤔 Думаю...")
    try:
        reply = ask_claude(text)
        await msg.edit_text(reply, reply_markup=main_keyboard())
    except Exception as e:
        await msg.edit_text(f"❌ Ошибка: {str(e)}", reply_markup=main_keyboard())

def main():
    app = Application.builder().token(TELEGRAM_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle))
    print("✅ Орион запущен!")
    app.run_polling(drop_pending_updates=True)

if __name__ == "__main__":
    main()
