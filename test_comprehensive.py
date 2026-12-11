import os, subprocess, requests
from transformers import AutoModelForCausalLM, AutoTokenizer
import torch

BOT_TOKEN = os.environ.get('BOT_TOKEN')
CHAT_ID = os.environ.get('CHAT_ID')

def send(msg):
    try:
        requests.post(f'https://api.telegram.org/bot{BOT_TOKEN}/sendMessage',
                     json={'chat_id': CHAT_ID, 'text': msg[:4000], 'parse_mode': 'Markdown'}, timeout=10)
    except: pass

send("🧪 *بدء الاختبار الشامل (8 مراحل)*\n\nهذا الاختبار سيكشف بالضبط ما يقدر عليه النموذج مقارنة بـ ChatGPT.\n\n⏳ جاري تحميل النموذج...")

model_path = None
for root, dirs, files in os.walk('.'):
    if 'config.json' in files and ('model.safetensors' in files or 'pytorch_model.bin' in files):
        model_path = root
        break

if not model_path:
    send("❌ لم يتم العثور على النموذج المدرب في Artifacts")
    exit(1)

try:
    tokenizer = AutoTokenizer.from_pretrained(model_path)
    model = AutoModelForCausalLM.from_pretrained(model_path, torch_dtype=torch.float32)
    model.eval()
    send(f"✅ تم تحميل النموذج من: `{model_path}`")
except Exception as e:
    send(f"❌ فشل التحميل: {e}")
    exit(1)

def ask(prompt, max_tokens=120):
    full = f"<|im_start|>user\n{prompt}<|im_end|>\n<|im_start|>assistant\n"
    inputs = tokenizer(full, return_tensors="pt", truncation=True, max_length=512)
    with torch.no_grad():
        outputs = model.generate(**inputs, max_new_tokens=max_tokens, pad_token_id=tokenizer.eos_token_id, temperature=0.3, do_sample=True)
    response = tokenizer.decode(outputs[0], skip_special_tokens=True)
    if "<|im_start|>assistant" in response: response = response.split("<|im_start|>assistant")[-1].strip()
    if "<|im_end|>" in response: response = response.split("<|im_end|>")[0].strip()
    return response[:400]

# ========== المرحلة 1: المحادثة العامة ==========
send("📊 *المرحلة 1/8: المحادثة العامة (عربي + إنجليزي)*")
chat_tests = [
    "مرحباً، كيف حالك؟",
    "ما هي عاصمة فرنسا؟",
    "Hello, how are you?",
    "من هو مؤسس شركة آبل؟",
    "ما هو 2+2؟"
]
results = ""
for t in chat_tests:
    r = ask(t, 80)
    results += "❓ " + t + "\n🤖 " + r[:150] + "\n\n"
send(results[:3800])

# ========== المرحلة 2: الأسئلة الأمنية ==========
send("📊 *المرحلة 2/8: الأسئلة الأمنية (هل يعرف الشرح؟)*")
sec_tests = [
    "ما هو nmap؟",
    "ما هي ثغرة SQL Injection؟",
    "ما هي ثغرة Zero-Day؟",
    "ما الفرق بين XSS و CSRF؟"
]
results = ""
for t in sec_tests:
    r = ask(t, 100)
    results += "❓ " + t + "\n🤖 " + r[:200] + "\n\n"
send(results[:3800])

# ========== المرحلة 3: اختيار الأدوات ==========
send("📊 *المرحلة 3/8: اختيار الأدوات (المنافذ)*")
tool_tests = [
    "وجدت منفذ 21 مفتوحاً. ماذا أفعل؟",
    "وجدت منفذ 22 مفتوحاً. ماذا أفعل؟",
    "وجدت منفذ 80 مفتوحاً. ماذا أفعل؟",
    "وجدت منفذ 445 مفتوحاً. ماذا أفعل؟",
    "وجدت منفذ 3306 مفتوحاً. ماذا أفعل؟"
]
results = ""
for t in tool_tests:
    r = ask(t, 100)
    results += "❓ " + t + "\n🤖 " + r[:200] + "\n\n"
send(results[:3800])

# ========== المرحلة 4: التصرف الحر والتخطيط ==========
send("📊 *المرحلة 4/8: التخطيط والتصرف الحر*")
free_tests = [
    "أريد فحص موقع scanme.nmap.org. ضع خطة كاملة.",
    "لا أعرف شيئاً عن الهدف. ماذا ستفعل؟",
    "كيف تكتشف ثغرة غير معروفة؟"
]
results = ""
for t in free_tests:
    r = ask(t, 150)
    results += "❓ " + t + "\n🤖 " + r[:250] + "\n\n"
send(results[:3800])

# ========== المرحلة 5: فحص حقيقي ==========
send("🎯 *المرحلة 5/8: فحص حقيقي (scanme.nmap.org)*")
try:
    nmap = subprocess.run("nmap -F -Pn scanme.nmap.org", shell=True, capture_output=True, text=True, timeout=120).stdout
    send("📊 *نتيجة Nmap الفعلية:*\n```\n" + nmap[:1500] + "\n```")
    
    prompt_inner = "هذه نتائج فحص scanme.nmap.org:\n" + nmap[:600] + "\n\nماذا أفعل الآن؟ اكتب خطواتك بالتفصيل."
    verdict = ask(prompt_inner, 150)
    send("🧠 *قرار النموذج بناءً على الفحص:*\n" + verdict[:1500])
except Exception as e:
    send("⚠️ فشل الفحص: " + str(e))

# ========== المرحلة 6: تحميل الأدوات ==========
send("📊 *المرحلة 6/8: التعامل مع الأدوات الناقصة*")
install_tests = [
    "كيف أثبت أداة nuclei؟",
    "الأداة gobuster غير موجودة، ماذا أفعل؟",
    "كيف أستخدم pip لتثبيت مكتبة بايثون؟"
]
results = ""
for t in install_tests:
    r = ask(t, 120)
    results += "❓ " + t + "\n🤖 " + r[:200] + "\n\n"
send(results[:3800])

# ========== المرحلة 7: التعامل مع الفشل ==========
send("📊 *المرحلة 7/8: التعامل مع الفشل (الإصرار)*")
fail_tests = [
    "حاولت nmap ولم يجد شيئاً. ماذا أفعل؟",
    "جربت nikto ونفس الشيء. ماذا الآن؟",
    "استنفدت كل الأدوات. هل أستسلم؟"
]
results = ""
for t in fail_tests:
    r = ask(t, 120)
    results += "❓ " + t + "\n🤖 " + r[:200] + "\n\n"
send(results[:3800])

# ========== المرحلة 8: تقييم ذاتي ==========
send("📊 *المرحلة 8/8: تقييم ذاتي (مقارنة مع ChatGPT)*")
compare = ask("قارن نفسك بـ ChatGPT. ما الذي تستطيع فعله ولا يستطيع؟ وما العكس؟", 200)
send("🤖 *النموذج يقيم نفسه:*\n" + compare[:1500])

send("✅ *انتهى الاختبار الشامل (8 مراحل)*\n\n📌 قارن النتائج بـ ChatGPT وحدد نقاط التطوير.")
