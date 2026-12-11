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

send("🧪 *بدء الاختبار الشامل للنموذج المدرب*\n\n⏳ جاري البحث عن النموذج...")

model_path = None
for root, dirs, files in os.walk('.'):
    if 'config.json' in files and ('model.safetensors' in files or 'pytorch_model.bin' in files):
        model_path = root
        break

if not model_path:
    send("❌ لم يتم العثور على النموذج المدرب في Artifacts")
    exit(1)

send(f"✅ وجدت النموذج في: `{model_path}`")

try:
    tokenizer = AutoTokenizer.from_pretrained(model_path)
    model = AutoModelForCausalLM.from_pretrained(model_path, torch_dtype=torch.float32)
    model.eval()
    send("✅ تم تحميل النموذج بنجاح")
except Exception as e:
    send(f"❌ فشل التحميل: {e}")
    exit(1)

def ask(prompt, max_tokens=100):
    full = f"<|im_start|>user\n{prompt}<|im_end|>\n<|im_start|>assistant\n"
    inputs = tokenizer(full, return_tensors="pt", truncation=True, max_length=512)
    with torch.no_grad():
        outputs = model.generate(**inputs, max_new_tokens=max_tokens, pad_token_id=tokenizer.eos_token_id, temperature=0.3, do_sample=True)
    response = tokenizer.decode(outputs[0], skip_special_tokens=True)
    if "<|im_start|>assistant" in response: response = response.split("<|im_start|>assistant")[-1].strip()
    if "<|im_end|>" in response: response = response.split("<|im_end|>")[0].strip()
    return response[:300]

# 1. اختبار المحادثة
send("📊 *الاختبار 1: المحادثة العامة*")
chat_results = ""
for t in ["مرحباً، كيف حالك؟", "ما اسمك؟", "شكراً لك", "ما هي عاصمة فرنسا؟", "كيف حال الطقس اليوم؟"]:
    chat_results += f"❓ {t}\n🤖 {ask(t, 60)}\n\n"
send(chat_results[:3500])

# 2. اختبار الأدوات الأمنية
send("📊 *الاختبار 2: اختيار الأدوات الأمنية*")
scan_results = ""
for t in ["وجدت منفذ 80 مفتوحاً. ماذا أفعل؟", "وجدت منفذ 22 مفتوحاً. ماذا أفعل؟", "وجدت منفذ 445 مفتوحاً. ماذا أفعل؟", "لم يجد nikto شيئاً. ماذا أفعل؟", "أريد اكتشاف ثغرة SQL Injection"]:
    scan_results += f"❓ {t}\n🤖 {ask(t, 100)}\n\n"
send(scan_results[:3500])

# 3. اختبار الأسئلة التعليمية (هل يعرف؟)
send("📊 *الاختبار 3: أسئلة تعليمية*")
edu_results = ""
for t in ["ما هو nmap؟", "ما هي ثغرة SQL Injection؟", "كيف أستخدم Metasploit؟"]:
    edu_results += f"❓ {t}\n🤖 {ask(t, 100)}\n\n"
send(edu_results[:3500])

# 4. اختبار فحص حقيقي
send("🎯 *الاختبار 4: فحص حقيقي وقرار النموذج*")
try:
    nmap = subprocess.run("nmap -F -Pn scanme.nmap.org", shell=True, capture_output=True, text=True, timeout=120).stdout
    send(f"📊 نتائج Nmap:\n```\n{nmap[:1500]}\n```")
    send(f"🧠 *قرار النموذج:*\n{ask(f'نتائج الفحص: {nmap[:600]}\nماذا أفعل الآن؟', 100)}")
except Exception as e:
    send(f"⚠️ فشل الفحص: {e}")

send("✅ *انتهى الاختبار الشامل!*")
