import telebot
from telebot import types
import subprocess, threading, os, re
from transformers import AutoModelForCausalLM, AutoTokenizer
import torch

BOT_TOKEN = os.getenv("BOT_TOKEN")
BOT_DIR = os.path.dirname(os.path.abspath(__file__))
bot = telebot.TeleBot(BOT_TOKEN)

# تحميل النموذج
MODEL_PATH = os.path.join(BOT_DIR, "merged_agent")
try:
    tokenizer = AutoTokenizer.from_pretrained(MODEL_PATH)
    model = AutoModelForCausalLM.from_pretrained(MODEL_PATH, torch_dtype=torch.float32)
    model.eval()
except Exception as e:
    print(f"❌ فشل تحميل النموذج: {e}")
    exit(1)

def ask_model(prompt, max_tokens=80):
    # إصلاح: إزالة system prompt ليتطابق مع التدريب
    full = f"<|im_start|>user\n{prompt}<|im_end|>\n<|im_start|>assistant\n"
    inputs = tokenizer(full, return_tensors="pt", truncation=True, max_length=512)
    with torch.no_grad():
        outputs = model.generate(
            **inputs, max_new_tokens=max_tokens,
            pad_token_id=tokenizer.eos_token_id,
            temperature=0.7, do_sample=True, top_p=0.9
        )
    response = tokenizer.decode(outputs[0], skip_special_tokens=True)
    if "<|im_start|>assistant" in response: response = response.split("<|im_start|>assistant")[-1].strip()
    if "<|im_end|>" in response: response = response.split("<|im_end|>")[0].strip()
    
    # حماية: إذا كرر النموذج الأوامر، نعيد رد افتراضي
    if "system" in response or "user" in response or "assistant" in response or len(response) < 2:
        return "أنا مساعدك الذكي، كيف يمكنني مساعدتك اليوم؟"
    return response

# ==========================================
# 🎭 الوكلاء (نسخة مبسطة وفعالة)
# ==========================================
class ChatAgent:
    name = "💬 المتحدث"
    def respond(self, msg, ctx=""):
        return ask_model(f"رد على هذه الرسالة بشكل طبيعي ومختصر: {msg}")

class ScannerAgent:
    name = "🔍 الفاحص"
    def respond(self, msg, ctx=""):
        target = re.search(r'https?://[^\s]+|\b(?:\d{1,3}\.){3}\d{1,3}\b|\b[a-zA-Z0-9-]+\.[a-zA-Z]{2,}\b', msg)
        if not target: return None
        target_clean = target.group(0).replace("http://","").replace("https://","").split("/")[0]
        try:
            res = subprocess.run(f"nmap -F -Pn {target_clean}", shell=True, capture_output=True, text=True, timeout=120).stdout
            open_ports = re.findall(r'(\d+)/tcp\s+open', res)
            if open_ports: return f"✅ فحص `{target_clean}`: تم اكتشاف المنافذ المفتوحة: {', '.join(open_ports)}"
            return f"✅ فحص `{target_clean}`: لا توجد منافذ مفتوحة (الهدف محمي)."
        except Exception as e: return f"❌ فشل الفحص: {e}"

class SearcherAgent:
    name = "🌐 الباحث"
    def respond(self, msg, ctx=""):
        # تجاهل التحيات القصيرة
        if len(msg) < 8 or any(w in msg for w in ["مرحبا", "السلام", "من انت", "كيف حالك"]):
            return None
        try:
            from duckduckgo_search import DDGS
            with DDGS() as ddgs: results = list(ddgs.text(msg[:100], max_results=2))
            if results: return "🔗 معلومات من الإنترنت:\n" + "\n".join([f"- {r['title']}" for r in results])
            return None
        except: return None

# ==========================================
# 🎭 المنسق (بدون تدخل النموذج)
# ==========================================
class AgentCouncil:
    def __init__(self):
        self.agents = [ChatAgent(), ScannerAgent(), SearcherAgent()]
    
    def process(self, user_msg, chat_id):
        bot.send_message(chat_id, "🧠 *جاري تحليل طلبك...*")
        
        results = {}
        threads = []
        for agent in self.agents:
            def run_agent(a=agent):
                res = a.respond(user_msg)
                if res: results[a.name] = res
            
            t = threading.Thread(target=run_agent)
            t.start()
            threads.append(t)
        for t in threads: t.join(timeout=60)
        
        final_msg = ""
        
        # 1. إذا وجد الفاحص شيئاً
        if "🔍 الفاحص" in results:
            final_msg = f"📊 *نتيجة الفحص:*\n{results['🔍 الفاحص']}\n\n"
            
        # 2. إذا وجد الباحث شيئاً
        if "🌐 الباحث" in results:
            final_msg += f"🌐 *معلومات إضافية:*\n{results['🌐 الباحث']}\n\n"
            
        # 3. إذا لم يوجد فحص أو بحث، استخدم المحادثة
        if not final_msg:
            chat_reply = results.get("💬 المتحدث", "مرحباً! أرسل لي رابطاً لفحصه أو سؤالاً أمنياً.")
            final_msg = f"💬 {chat_reply}"
            
        bot.send_message(chat_id, final_msg, parse_mode="Markdown")

council = AgentCouncil()

@bot.message_handler(commands=['start'])
def start(message):
    bot.send_message(message.chat.id, "🤖 *مرحباً بك!*\nأنا مساعدك الأمني السحابي.\nأرسل رابطاً لفحصه (مثل: `افحص scanme.nmap.org`) أو اسألني سؤالاً.", parse_mode="Markdown")

@bot.message_handler(func=lambda message: True)
def handle_msg(message):
    if not message.text: return
    threading.Thread(target=council.process, args=(message.text.strip(), message.chat.id)).start()

print("🚀 البوت السحابي يعمل الآن!")
bot.infinity_polling()
