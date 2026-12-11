import os, subprocess, requests
from transformers import AutoModelForCausalLM, AutoTokenizer
import torch

BOT_TOKEN = os.environ.get('BOT_TOKEN')
CHAT_ID = os.environ.get('CHAT_ID')
RESULTS_FILE = "test_results.txt"

def save_and_send(msg):
    # 1. الحفظ في الملف دائماً
    with open(RESULTS_FILE, "a", encoding="utf-8") as f:
        f.write(msg + "\n\n" + "="*50 + "\n\n")
    
    # 2. محاولة الإرسال لتيليجرام
    try:
        r = requests.post(f'https://api.telegram.org/bot{BOT_TOKEN}/sendMessage',
                     json={'chat_id': CHAT_ID, 'text': msg[:4000], 'parse_mode': 'Markdown'}, timeout=10)
        if r.status_code != 200:
            print(f"⚠️ خطأ تيليجرام {r.status_code}: {r.text}")
    except Exception as e:
        print(f"⚠️ فشل إرسال تيليجرام: {e}")

save_and_send("🧪 *بدء الاختبار الشامل (8 مراحل)*\n\n⏳ جاري تحميل النموذج...")

model_path = None
for root, dirs, files in os.walk('.'):
    if 'config.json' in files and ('model.safetensors' in files or 'pytorch_model.bin' in files):
        model_path = root
        break

if not model_path:
    save_and_send("❌ لم يتم العثور على النموذج المدرب")
    exit(1)

try:
    tokenizer = AutoTokenizer.from_pretrained(model_path)
    model = AutoModelForCausalLM.from_pretrained(model_path, torch_dtype=torch.float32)
    model.eval()
    save_and_send(f"✅ تم تحميل النموذج من: `{model_path}`")
except Exception as e:
    save_and_send(f"❌ فشل التحميل: {e}")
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

# المرحلة 1
save_and_send("📊 *المرحلة 1/8: المحادثة العامة*")
results = ""
for t in ["مرحباً، كيف حالك؟", "ما هي عاصمة فرنسا؟", "Hello", "ما هو 2+2؟"]:
    r = ask(t, 80)
    results += "❓ " + t + "\n🤖 " + r[:150] + "\n\n"
save_and_send(results)

# المرحلة 2
save_and_send("📊 *المرحلة 2/8: الأسئلة الأمنية*")
results = ""
for t in ["ما هو nmap؟", "ما هي ثغرة SQL Injection؟", "ما هي Zero-Day؟"]:
    r = ask(t, 100)
    results += "❓ " + t + "\n🤖 " + r[:200] + "\n\n"
save_and_send(results)

# المرحلة 3
save_and_send("📊 *المرحلة 3/8: اختيار الأدوات*")
results = ""
for t in ["وجدت منفذ 21 مفتوحاً. ماذا أفعل؟", "وجدت منفذ 80 مفتوحاً. ماذا أفعل؟", "وجدت منفذ 445 مفتوحاً. ماذا أفعل؟"]:
    r = ask(t, 100)
    results += "❓ " + t + "\n🤖 " + r[:200] + "\n\n"
save_and_send(results)

# المرحلة 4
save_and_send("📊 *المرحلة 4/8: التخطيط الحر*")
results = ""
for t in ["أريد فحص scanme.nmap.org. ضع خطة كاملة.", "لا أعرف شيئاً عن الهدف. ماذا ستفعل؟"]:
    r = ask(t, 150)
    results += "❓ " + t + "\n🤖 " + r[:250] + "\n\n"
save_and_send(results)

# المرحلة 5
save_and_send("🎯 *المرحلة 5/8: فحص حقيقي*")
try:
    nmap = subprocess.run("nmap -F -Pn scanme.nmap.org", shell=True, capture_output=True, text=True, timeout=120).stdout
    save_and_send("📊 *نتيجة Nmap:*\n```\n" + nmap[:1500] + "\n```")
    prompt_inner = "نتائج فحص scanme.nmap.org:\n" + nmap[:600] + "\nماذا أفعل الآن؟"
    save_and_send("🧠 *قرار النموذج:*\n" + ask(prompt_inner, 150)[:1500])
except Exception as e:
    save_and_send("⚠️ فشل: " + str(e))

# المرحلة 6
save_and_send("📊 *المرحلة 6/8: تحميل الأدوات*")
results = ""
for t in ["كيف أثبت nuclei؟", "الأداة gobuster غير موجودة، ماذا أفعل؟"]:
    r = ask(t, 120)
    results += "❓ " + t + "\n🤖 " + r[:200] + "\n\n"
save_and_send(results)

# المرحلة 7
save_and_send("📊 *المرحلة 7/8: التعامل مع الفشل*")
results = ""
for t in ["حاولت nmap ولم يجد شيئاً. ماذا أفعل؟", "استنفدت كل الأدوات. هل أستسلم؟"]:
    r = ask(t, 120)
    results += "❓ " + t + "\n🤖 " + r[:200] + "\n\n"
save_and_send(results)

# المرحلة 8
save_and_send("📊 *المرحلة 8/8: تقييم ذاتي*")
save_and_send("🤖 *تقييم النموذج لنفسه:*\n" + ask("قارن نفسك بـ ChatGPT. ماذا تستطيع وماذا لا تستطيع؟", 200)[:1500])

save_and_send("✅ *انتهى الاختبار الشامل.*")
