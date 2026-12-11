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

send("🧪 *بدء اختبار النموذج المدرب*\n\n⏳ جاري البحث عن النموذج...")

# البحث عن النموذج
model_path = None
for root, dirs, files in os.walk('.'):
    if 'config.json' in files and ('model.safetensors' in files or 'pytorch_model.bin' in files):
        model_path = root
        break

if not model_path:
    send("❌ لم يتم العثور على النموذج المدرب في Artifacts")
    exit(1)

send(f"✅ وجدت النموذج في: `{model_path}`")

# تحميل النموذج
try:
    tokenizer = AutoTokenizer.from_pretrained(model_path)
    model = AutoModelForCausalLM.from_pretrained(model_path, torch_dtype=torch.float32)
    model.eval()
    send("✅ تم تحميل النموذج بنجاح")
except Exception as e:
    send(f"❌ فشل التحميل: {e}")
    exit(1)

# دالة توليد
def ask(prompt, max_tokens=100):
    full = f"<|im_start|>user\n{prompt}<|im_end|>\n<|im_start|>assistant\n"
    inputs = tokenizer(full, return_tensors="pt", truncation=True, max_length=512)
    with torch.no_grad():
        outputs = model.generate(**inputs, max_new_tokens=max_tokens, pad_token_id=tokenizer.eos_token_id, temperature=0.3, do_sample=True)
    response = tokenizer.decode(outputs[0], skip_special_tokens=True)
    if "<|im_start|>assistant" in response:
        response = response.split("<|im_start|>assistant")[-1].strip()
    if "<|im_end|>" in response:
        response = response.split("<|im_end|>")[0].strip()
    return response[:300]

# اختبارات المحادثة
send("📊 *الاختبار 1: المحادثة العامة*")
chat_tests = ["مرحباً، كيف حالك؟", "ما اسمك؟", "شكراً لك"]
chat_results = ""
for t in chat_tests:
    r = ask(t, 60)
    chat_results += f"❓ {t}\n🤖 {r}\n\n"
send(chat_results[:3500])

# اختبارات الفحص
send("📊 *الاختبار 2: الفحص الأمني*")
scan_tests = [
    "أريد فحص منفذ 80، ماذا أفعل؟",
    "وجدت منفذ 22 مفتوحاً. ماذا أفعل؟",
    "لم يجد nikto شيئاً. ماذا أفعل؟"
]
scan_results = ""
for t in scan_tests:
    r = ask(t, 100)
    scan_results += f"❓ {t}\n🤖 {r}\n\n"
send(scan_results[:3500])

# اختبار فحص حقيقي
send("🎯 *الاختبار 3: فحص حقيقي على scanme.nmap.org*")
try:
    nmap = subprocess.run("nmap -F -Pn scanme.nmap.org", shell=True, capture_output=True, text=True, timeout=120).stdout
    send(f"📊 نتائج Nmap:\n```\n{nmap[:1500]}\n```")
    
    # إعطاء النتائج للنموذج
    verdict = ask(f"نتائج الفحص: {nmap[:600]}\nماذا أفعل الآن؟", 100)
    send(f"🧠 *قرار النموذج:*\n{verdict}")
except Exception as e:
    send(f"⚠️ فشل الفحص: {e}")

send("✅ *انتهى اختبار النموذج!*")
