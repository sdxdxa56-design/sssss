import telebot
from telebot import types
import subprocess, sqlite3, threading, requests, os

BOT_TOKEN = os.getenv("BOT_TOKEN")
GITHUB_TOKEN = os.getenv("GITHUB_TOKEN")
REPO = "sdxdxa56-design/sssss"
DB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ultimate_scanner.db")
bot = telebot.TeleBot(BOT_TOKEN)

conn = sqlite3.connect(DB)
conn.execute('CREATE TABLE IF NOT EXISTS targets (id INTEGER PRIMARY KEY, ip TEXT UNIQUE, status TEXT)')
conn.commit()
conn.close()

@bot.message_handler(commands=['start'])
def start(message):
    markup = types.InlineKeyboardMarkup(row_width=2)
    markup.add(
        types.InlineKeyboardButton("➕ إضافة هدف", callback_data="add"),
        types.InlineKeyboardButton("📊 التقارير", callback_data="report")
    )
    markup.add(
        types.InlineKeyboardButton("💻 فحص محلي", callback_data="local"),
        types.InlineKeyboardButton("☁️ فحص سحابي", callback_data="cloud")
    )
    bot.send_message(message.chat.id, "🤖 نظام الفحص المزدوج\nاختر:", reply_markup=markup)

@bot.callback_query_handler(func=lambda call: True)
def callback(call):
    if call.data == "add":
        bot.send_message(call.message.chat.id, "أرسل IP:")
        bot.register_next_step_handler(call.message, save_target)
    elif call.data == "local":
        run_actions(call.message.chat.id, "local")
    elif call.data == "cloud":
        run_actions(call.message.chat.id, "cloud")
    elif call.data == "report":
        c = sqlite3.connect(DB)
        rows = c.execute("SELECT ip, status FROM targets").fetchall()
        c.close()
        txt = "📊 الأهداف:\n" + "\n".join([f"- {r[0]}: {r[1]}" for r in rows]) if rows else "لا توجد أهداف."
        bot.send_message(call.message.chat.id, txt)

def save_target(message):
    ip = message.text.strip()
    c = sqlite3.connect(DB)
    try:
        c.execute("INSERT INTO targets (ip, status) VALUES (?, 'pending')", (ip,))
        c.commit()
        bot.send_message(message.chat.id, f"✅ تم حفظ {ip}")
    except:
        bot.send_message(message.chat.id, "موجود مسبقاً.")
    c.close()

def run_actions(chat_id, mode):
    c = sqlite3.connect(DB)
    targets = c.execute("SELECT ip FROM targets WHERE status='pending'").fetchall()
    c.close()
    if not targets:
        return bot.send_message(chat_id, "لا توجد أهداف. أضف هدفاً أولاً.")
    for t in targets:
        ip = t[0]
        if mode == "local":
            threading.Thread(target=run_local, args=(ip, chat_id)).start()
        else:
            threading.Thread(target=run_cloud, args=(ip, chat_id)).start()

def run_local(ip, chat_id):
    bot.send_message(chat_id, f"💻 فحص محلي لـ {ip}...")
    result = subprocess.run(["python3", "local_agent.py", ip], capture_output=True, text=True)
    out = (result.stdout + result.stderr)[:3500]
    bot.send_message(chat_id, f"📊 النتيجة:\n```\n{out}\n```", parse_mode="Markdown")
    c = sqlite3.connect(DB)
    c.execute("UPDATE targets SET status='done' WHERE ip=?", (ip,))
    c.commit()
    c.close()

def run_cloud(ip, chat_id):
    bot.send_message(chat_id, f"☁️ إرسال الطلب إلى GitHub لفحص {ip}...")
    url = f"https://api.github.com/repos/{REPO}/actions/workflows/scan_cloud.yml/dispatches"
    headers = {"Authorization": f"token {GITHUB_TOKEN}", "Accept": "application/vnd.github.v3+json"}
    data = {"ref": "main", "inputs": {"target": ip, "chat_id": str(chat_id)}}
    r = requests.post(url, headers=headers, json=data)
    if r.status_code == 204:
        bot.send_message(chat_id, "✅ تم الإرسال! سيصلك التقرير خلال دقائق.")
    else:
        bot.send_message(chat_id, f"❌ خطأ: {r.text}")

print("🚀 البوت يعمل...")
bot.infinity_polling()
