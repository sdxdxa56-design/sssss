import telebot
from telebot import types
import subprocess, threading, os, re, json
from transformers import AutoModelForCausalLM, AutoTokenizer
import torch

BOT_TOKEN = os.getenv("BOT_TOKEN")
BOT_DIR = os.path.dirname(os.path.abspath(__file__))
bot = telebot.TeleBot(BOT_TOKEN)

# مسار النموذج في السحابة
MODEL_PATH = os.path.join(BOT_DIR, "merged_agent")

print(f"🧠 [1] جاري تحميل النموذج من: {MODEL_PATH}")
try:
    tokenizer = AutoTokenizer.from_pretrained(MODEL_PATH)
    model = AutoModelForCausalLM.from_pretrained(MODEL_PATH, torch_dtype=torch.float32)
    model.eval()
    print("✅ تم تحميل النموذج بنجاح.")
except Exception as e:
    print(f"❌ فشل تحميل النموذج: {e}")
    exit(1)

def ask_model(prompt, max_tokens=150, temperature=0.7):
    full = f"<|im_start|>system\nأنت مساعد ذكي متخصص. أجب بإيجاز وبالعربية.\n<|im_end|>\n<|im_start|>user\n{prompt}<|im_end|>\n<|im_start|>assistant\n"
    inputs = tokenizer(full, return_tensors="pt", truncation=True, max_length=1024)
    with torch.no_grad():
        outputs = model.generate(
            **inputs, max_new_tokens=max_tokens,
            pad_token_id=tokenizer.eos_token_id,
            temperature=temperature, do_sample=True, top_p=0.9
        )
    response = tokenizer.decode(outputs[0], skip_special_tokens=True)
    if "<|im_start|>assistant" in response: response = response.split("<|im_start|>assistant")[-1].strip()
    if "<|im_end|>" in response: response = response.split("<|im_end|>")[0].strip()
    return response[:500]

# ==========================================
# 🎭 الوكلاء الخمسة
# ==========================================
class ChatAgent:
    name = "💬 المتحدث"
    def respond(self, msg, ctx=""):
        return ask_model(f"رد على المستخدم بشكل ودود ومختصر:\n{msg}", max_tokens=100)

class PlannerAgent:
    name = "🎯 المخطط"
    def respond(self, msg, ctx=""):
        return ask_model(f"ضع خطة من 3-5 خطوات لهذا الطلب (أو قل 'لا يحتاج تخطيط'):\n{msg}", max_tokens=150)

class ScannerAgent:
    name = "🔍 الفاحص"
    def respond(self, msg, ctx=""):
        target = re.search(r'https?://[^\s]+|\b(?:\d{1,3}\.){3}\d{1,3}\b|\b[a-zA-Z0-9-]+\.[a-zA-Z]{2,}\b', msg)
        if not target: return "لا يوجد هدف محدد للفحص."
        target_clean = target.group(0).replace("http://","").replace("https://","").split("/")[0]
        try:
            res = subprocess.run(f"nmap -F -Pn {target_clean}", shell=True, capture_output=True, text=True, timeout=120).stdout
            open_ports = re.findall(r'(\d+)/tcp\s+open', res)
            if open_ports: return f"✅ فحص {target_clean}: منافذ مفتوحة = {', '.join(open_ports)}"
            return f"✅ فحص {target_clean}: لا توجد منافذ مفتوحة ظاهرة."
        except Exception as e: return f"❌ فشل الفحص: {e}"

class AnalystAgent:
    name = "📊 المحلل"
    def respond(self, msg, ctx=""):
        return ask_model(f"حلل هذه الرسالة أو النتائج في 2-3 أسطر:\n{msg}", max_tokens=120)

class SearcherAgent:
    name = "🌐 الباحث"
    def respond(self, msg, ctx=""):
        try:
            from duckduckgo_search import DDGS
            with DDGS() as ddgs: results = list(ddgs.text(msg[:100], max_results=2))
            if results: return "🔗 معلومات من الإنترنت:\n" + "\n".join([f"- {r['title']}" for r in results])
            return "لم أجد معلومات مباشرة."
        except: return "البحث غير متاح حالياً."

# ==========================================
# 🎭 مجلس الوكلاء
# ==========================================
class AgentCouncil:
    def __init__(self):
        self.agents = [ChatAgent(), PlannerAgent(), ScannerAgent(), AnalystAgent(), SearcherAgent()]
    
    def process(self, user_msg, chat_id):
        bot.send_message(chat_id, f"🧠 *مجلس الوكلاء يستعد...*")
        results = {}
        threads = []
        for agent in self.agents:
            def run_agent(a=agent): results[a.name] = a.respond(user_msg)
            t = threading.Thread(target=run_agent)
            t.start()
            threads.append(t)
        for t in threads: t.join(timeout=60)
        
        opinions_msg = "📋 *آراء الوكلاء:*\n\n"
        for name, opinion in results.items():
            opinions_msg += f"*{name}:*\n{opinion[:300]}\n\n"
            if len(opinions_msg) > 3500:
                bot.send_message(chat_id, opinions_msg, parse_mode="Markdown")
                opinions_msg = ""
        if opinions_msg: bot.send_message(chat_id, opinions_msg[:3900], parse_mode="Markdown")
        
        bot.send_message(chat_id, "🧩 *الرئيس يدمج الآراء...*")
        synthesis_prompt = f"أنت رئيس المجلس. ادمج آراء الوكلاء في إجابة واحدة شاملة:\n{json.dumps(results, ensure_ascii=False)}"
        bot.send_message(chat_id, f"✅ *الإجابة النهائية:*\n\n{ask_model(synthesis_prompt, max_tokens=250)}", parse_mode="Markdown")

council = AgentCouncil()

@bot.message_handler(commands=['start'])
def start(message):
    bot.send_message(message.chat.id, "🤖 *مرحباً بك في مجلس الوكلاء السحابي!*\nأرسل أي رسالة وسأستشير 5 وكلاء لخدمتك.", parse_mode="Markdown")

@bot.message_handler(func=lambda message: True)
def handle_msg(message):
    if not message.text: return
    threading.Thread(target=council.process, args=(message.text.strip(), message.chat.id)).start()

print("🚀 مجلس الوكلاء السحابي يعمل الآن!")
bot.infinity_polling()
