import telebot
from telebot import types
import subprocess, threading, os, re, json
from transformers import AutoModelForCausalLM, AutoTokenizer
import torch

BOT_TOKEN = os.getenv("BOT_TOKEN")
BOT_DIR = os.path.dirname(os.path.abspath(__file__))
bot = telebot.TeleBot(BOT_TOKEN)

# ==========================================
# 🧠 تحميل النموذج (يعمل مع 1.5B أو 7B)
# ==========================================
print("🧠 [1] جاري تحميل النموذج...")
MODEL_PATH = os.path.join(BOT_DIR, "merged_agent")
if not os.path.exists(MODEL_PATH):
    MODEL_PATH = os.path.join(BOT_DIR, "my_trained_agent")

try:
    tokenizer = AutoTokenizer.from_pretrained(MODEL_PATH)
    model = AutoModelForCausalLM.from_pretrained(MODEL_PATH, torch_dtype=torch.float32)
    model.eval()
    print(f"✅ تم تحميل النموذج من: {MODEL_PATH}")
except Exception as e:
    print(f"❌ فشل تحميل النموذج: {e}")
    exit(1)

def ask_model(prompt, max_tokens=150, temperature=0.7):
    """دالة مساعدة لسؤال النموذج"""
    full = f"<|im_start|>system\nأنت مساعد ذكي متخصص. أجب بإيجاز وبالعربية.\n<|im_end|>\n<|im_start|>user\n{prompt}<|im_end|>\n<|im_start|>assistant\n"
    inputs = tokenizer(full, return_tensors="pt", truncation=True, max_length=1024)
    with torch.no_grad():
        outputs = model.generate(
            **inputs, max_new_tokens=max_tokens,
            pad_token_id=tokenizer.eos_token_id,
            temperature=temperature, do_sample=True,
            top_p=0.9
        )
    response = tokenizer.decode(outputs[0], skip_special_tokens=True)
    if "<|im_start|>assistant" in response:
        response = response.split("<|im_start|>assistant")[-1].strip()
    if "<|im_end|>" in response:
        response = response.split("<|im_end|>")[0].strip()
    return response[:500]

# ==========================================
# 🎭 الوكلاء الخمسة (كل واحد شخصية مختلفة)
# ==========================================

class ChatAgent:
    name = "💬 المتحدث"
    def respond(self, user_msg, context=""):
        prompt = f"""أنت وكيل المحادثة. رد على المستخدم بشكل ودود ومختصر.
رسالة المستخدم: {user_msg}
السياق: {context}
ردك (بحد أقصى 3 أسطر):"""
        return ask_model(prompt, max_tokens=100)

class PlannerAgent:
    name = "🎯 المخطط"
    def respond(self, user_msg, context=""):
        prompt = f"""أنت وكيل التخطيط. إذا كان الطلب يحتاج خطة، ضع خطة من 3-5 خطوات.
إذا كان حديثاً عاماً، قل "لا يحتاج تخطيط".
رسالة المستخدم: {user_msg}
خطتك:"""
        return ask_model(prompt, max_tokens=150)

class ScannerAgent:
    name = "🔍 الفاحص"
    def respond(self, user_msg, context=""):
        target = self._extract_target(user_msg)
        if not target:
            return "لا يوجد هدف محدد للفحص."
        return self._scan(target)
    
    def _extract_target(self, msg):
        url_match = re.search(r'https?://[^\s]+', msg)
        if url_match: return url_match.group(0)
        ip_match = re.search(r'\b(?:\d{1,3}\.){3}\d{1,3}\b', msg)
        if ip_match: return ip_match.group(0)
        domain_match = re.search(r'\b[a-zA-Z0-9-]+\.[a-zA-Z]{2,}\b', msg)
        if domain_match: return domain_match.group(0)
        return None
    
    def _scan(self, target):
        target_clean = target.replace("http://","").replace("https://","").split("/")[0]
        try:
            result = subprocess.run(
                f"nmap -F -Pn {target_clean}",
                shell=True, capture_output=True, text=True, timeout=120
            )
            output = result.stdout[:800]
            open_ports = re.findall(r'(\d+)/tcp\s+open', output)
            if open_ports:
                return f"✅ فحص {target_clean}: منافذ مفتوحة = {', '.join(open_ports)}"
            else:
                return f"✅ فحص {target_clean}: لا توجد منافذ مفتوحة ظاهرة (قد يكون محمياً)."
        except Exception as e:
            return f"❌ فشل الفحص: {e}"

class AnalystAgent:
    name = "📊 المحلل"
    def respond(self, user_msg, context=""):
        prompt = f"""أنت وكيل التحليل. حلل الرسالة أو النتائج.
إذا كانت هناك نتائج فحص، اشرحها. وإلا، قدم تحليلاً موجزاً.
الرسالة/النتائج: {user_msg}
السياق: {context}
تحليلك (2-3 أسطر):"""
        return ask_model(prompt, max_tokens=120)

class SearcherAgent:
    name = "🌐 الباحث"
    def respond(self, user_msg, context=""):
        # بحث بسيط بدون API (DuckDuckGo)
        try:
            from duckduckgo_search import DDGS
            with DDGS() as ddgs:
                results = list(ddgs.text(user_msg[:100], max_results=2))
            if results:
                return "🔗 معلومات من الإنترنت:\n" + "\n".join([f"- {r['title']}" for r in results])
            return "لم أجد معلومات مباشرة."
        except:
            return "البحث غير متاح حالياً."

# ==========================================
# 🎭 مجلس الوكلاء (يستدعي الكل ثم يدمج)
# ==========================================
class AgentCouncil:
    def __init__(self):
        self.agents = [
            ChatAgent(),
            PlannerAgent(),
            ScannerAgent(),
            AnalystAgent(),
            SearcherAgent()
        ]
    
    def process(self, user_msg, chat_id):
        # 1. إعلام المستخدم
        bot.send_message(chat_id, f"🧠 *مجلس الوكلاء يستعد...*\nسأستشير {len(self.agents)} وكلاء.")
        
        # 2. تشغيل الوكلاء بالتوازي (أسرع)
        results = {}
        threads = []
        
        for agent in self.agents:
            def run_agent(a=agent):
                try:
                    results[a.name] = a.respond(user_msg)
                except Exception as e:
                    results[a.name] = f"خطأ: {e}"
            
            t = threading.Thread(target=run_agent)
            t.start()
            threads.append(t)
        
        for t in threads:
            t.join(timeout=90)  # حد أقصى 90 ثانية للوكيل الواحد
        
        # 3. عرض آراء الوكلاء (شفافية)
        opinions_msg = "📋 *آراء الوكلاء:*\n\n"
        for name, opinion in results.items():
            opinions_msg += f"*{name}:*\n{opinion[:400]}\n\n"
            if len(opinions_msg) > 3500:
                bot.send_message(chat_id, opinions_msg, parse_mode="Markdown")
                opinions_msg = ""
        
        if opinions_msg:
            bot.send_message(chat_id, opinions_msg[:3900], parse_mode="Markdown")
        
        # 4. الرئيس يدمج الآراء
        bot.send_message(chat_id, "🧩 *الرئيس يدمج الآراء...*")
        
        synthesis_prompt = f"""أنت رئيس مجلس الوكلاء. ادمج آراء الوكلاء في إجابة واحدة شاملة وموجزة.
رسالة المستخدم: {user_msg}
آراء الوكلاء:
{json.dumps(results, ensure_ascii=False, indent=2)}

الإجابة النهائية (5-7 أسطر):"""
        
        final_answer = ask_model(synthesis_prompt, max_tokens=250)
        
        bot.send_message(chat_id, f"✅ *الإجابة النهائية:*\n\n{final_answer}", parse_mode="Markdown")

council = AgentCouncil()

# ==========================================
# 🤖 أوامر البوت
# ==========================================
@bot.message_handler(commands=['start'])
def start(message):
    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton("🎯 فحص هدف", callback_data="scan_menu"))
    markup.add(types.InlineKeyboardButton("ℹ️ كيف يعمل النظام؟", callback_data="info"))
    bot.send_message(
        message.chat.id,
        "🤖 *مرحباً بك في نظام مجلس الوكلاء!*\n\n"
        "أنا 5 وكلاء يعملون معاً:\n"
        "💬 المتحدث | 🎯 المخطط | 🔍 الفاحص | 📊 المحلل | 🌐 الباحث\n\n"
        "أرسل لي أي رسالة، وسأستشيرهم جميعاً ثم أعطيك إجابة موحدة.\n\n"
        "أمثلة:\n"
        "• `مرحباً، من أنت؟`\n"
        "• `افحص scanme.nmap.org`\n"
        "• `ما هي ثغرة SQL Injection؟`",
        reply_markup=markup, parse_mode="Markdown"
    )

@bot.callback_query_handler(func=lambda call: True)
def callback(call):
    if call.data == "info":
        bot.send_message(
            call.message.chat.id,
            "🧠 *كيف يعمل النظام؟*\n\n"
            "1️⃣ تكتب رسالتك\n"
            "2️⃣ كل وكيل يفكر فيها من زاويته:\n"
            "   💬 المتحدث: كيف أرد عليك؟\n"
            "   🎯 المخطط: هل نحتاج خطة؟\n"
            "   🔍 الفاحص: هل هناك هدف للفحص؟\n"
            "   📊 المحلل: ماذا تعني النتائج؟\n"
            "   🌐 الباحث: هل أحتاج البحث؟\n"
            "3️⃣ الرئيس يدمج كل الآراء\n"
            "4️⃣ تصلك إجابة واحدة شاملة",
            parse_mode="Markdown"
        )
    elif call.data == "scan_menu":
        bot.send_message(call.message.chat.id, "🎯 أرسل الـ IP أو الرابط:")

@bot.message_handler(func=lambda message: True)
def handle_msg(message):
    user_msg = message.text.strip()
    if not user_msg: return
    
    # تشغيل مجلس الوكلاء في thread منفصل
    threading.Thread(
        target=council.process,
        args=(user_msg, message.chat.id)
    ).start()

print("🚀 مجلس الوكلاء يعمل الآن!")
bot.infinity_polling()
