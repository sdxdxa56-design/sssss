import telebot
from telebot import types
import subprocess, sqlite3, threading, requests, os, re

BOT_TOKEN = os.getenv("BOT_TOKEN")
GITHUB_TOKEN = os.getenv("GITHUB_TOKEN")
REPO = "sdxdxa56-design/sssss"
DB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ultimate_scanner.db")
bot = telebot.TeleBot(BOT_TOKEN)

conn = sqlite3.connect(DB)
conn.execute('CREATE TABLE IF NOT EXISTS targets (id INTEGER PRIMARY KEY, ip TEXT UNIQUE, status TEXT)')
conn.commit(); conn.close()

@bot.message_handler(commands=['start'])
def start(message):
    markup = types.InlineKeyboardMarkup(row_width=2)
    markup.add(types.InlineKeyboardButton("🔍 فحص هدف جديد", callback_data="new_scan"))
    markup.add(types.InlineKeyboardButton("📊 التقارير", callback_data="report"))
    bot.send_message(message.chat.id, "🤖 **مرحباً بك!**\nأنا مساعدك الأمني.\n\nيمكنك كتابة أي شيء تريده بالعربية، أو الضغط على زر (فحص هدف جديد).", reply_markup=markup, parse_mode="Markdown")

@bot.message_handler(func=lambda message: True)
def handle_msg(message):
    text = message.text.strip()
    
    # كشف الروابط أو الـ IP
    target_match = re.search(r'(https?://[^\s]+|\b(?:\d{1,3}\.){3}\d{1,3}\b|\b[a-zA-Z0-9-]+\.[a-zA-Z]{2,}\b)', text)
    
    if target_match:
        target = target_match.group(0).replace("http://", "").replace("https://", "").split("/")[0]
        ask_scan_type(message.chat.id, target)
    else:
        # محادثة عامة بالعربية
        if any(w in text for w in ['مرحبا', 'السلام', 'أهلا', 'هاي']):
            bot.reply_to(message, "أهلاً بك! 👋 أرسل لي IP أو رابط موقع لفحصه.")
        elif any(w in text for w in ['شكرا', 'مشكور']):
            bot.reply_to(message, "العفو! أنا هنا لخدمتك دائماً.")
        else:
            bot.reply_to(message, "لم أفهم قصدك تماماً. يرجى إرسال IP أو رابط للفحص، أو استخدم الأزرار المتاحة.")

@bot.callback_query_handler(func=lambda call: True)
def callback(call):
    if call.data == "new_scan":
        bot.send_message(call.message.chat.id, "🎯 أرسل لي عنوان IP أو رابط الموقع الذي تريد فحصه:")
    elif call.data == "report":
        c = sqlite3.connect(DB)
        rows = c.execute("SELECT ip, status FROM targets").fetchall()
        c.close()
        if not rows:
            bot.send_message(call.message.chat.id, "📊 لا توجد تقارير سابقة.")
        else:
            txt = "📊 **سجل الأهداف:**\n" + "\n".join([f"• `{r[0]}` - {r[1]}" for r in rows])
            bot.send_message(call.message.chat.id, txt, parse_mode="Markdown")
    elif call.data.startswith("local_"):
        target = call.data.replace("local_", "")
        threading.Thread(target=run_local, args=(target, call.message.chat.id)).start()
    elif call.data.startswith("cloud_"):
        target = call.data.replace("cloud_", "")
        threading.Thread(target=run_cloud, args=(target, call.message.chat.id)).start()

def ask_scan_type(chat_id, target):
    markup = types.InlineKeyboardMarkup(row_width=2)
    markup.add(
        types.InlineKeyboardButton("💻 فحص محلي (هاتفك)", callback_data=f"local_{target}"),
        types.InlineKeyboardButton("☁️ فحص سحابي (GitHub)", callback_data=f"cloud_{target}")
    )
    bot.send_message(chat_id, f"🎯 الهدف: `{target}`\n\nكيف تريد فحصه؟", reply_markup=markup, parse_mode="Markdown")

def run_local(target, chat_id):
    bot.send_message(chat_id, f"💻 **بدء الفحص المحلي:**\n🎯 الهدف: `{target}`\n⏳ جاري الفحص...", parse_mode="Markdown")
    try:
        result = subprocess.run(f"nmap -F -Pn {target}", shell=True, capture_output=True, text=True, timeout=300)
        output = result.stdout + result.stderr
        if len(output) > 3500: output = output[:3500] + "\n\n...(تم اختصار النتيجة)"
        bot.send_message(chat_id, f"📊 **نتيجة الفحص المحلي:**\n```\n{output}\n```", parse_mode="Markdown")
    except Exception as e:
        bot.send_message(chat_id, f"❌ خطأ: {e}")

def run_cloud(target, chat_id):
    bot.send_message(chat_id, f"☁️ **إرسال الطلب إلى GitHub:**\n🎯 الهدف: `{target}`", parse_mode="Markdown")
    url = f"https://api.github.com/repos/{REPO}/actions/workflows/scan_cloud.yml/dispatches"
    headers = {"Authorization": f"token {GITHUB_TOKEN}", "Accept": "application/vnd.github.v3+json"}
    data = {"ref": "main", "inputs": {"target": target, "chat_id": str(chat_id)}}
    try:
        r = requests.post(url, headers=headers, json=data, timeout=30)
        if r.status_code == 204:
            bot.send_message(chat_id, "✅ **تم الإرسال بنجاح!**\nسيصلك التقرير السحابي هنا خلال دقائق.")
        else:
            bot.send_message(chat_id, f"❌ خطأ في GitHub: {r.status_code}")
    except Exception as e:
        bot.send_message(chat_id, f"❌ خطأ في الاتصال: {e}")

print("🚀 البوت العربي يعمل الآن...")
bot.infinity_polling()
