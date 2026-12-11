import json, random

scenarios = []

# 1. المحادثة (100)
greetings = ["مرحباً", "السلام عليكم", "أهلاً", "هاي", "صباح الخير", "مساء الخير"]
responses_greet = [
    "أهلاً بك! أنا مساعدك الذكي. كيف أساعدك؟",
    "وعليكم السلام! تفضل، أنا هنا لخدمتك.",
    "مرحباً! أرسل لي أمرك وسأنفذه.",
    "أهلاً وسهلاً! ما الذي تحتاجه اليوم؟"
]
for g in greetings:
    for r in responses_greet:
        scenarios.append({"instruction": g, "response": r})

thanks = ["شكراً", "مشكور", "جزاك الله خيراً", "بارك الله فيك"]
for t in thanks:
    scenarios.append({"instruction": t, "response": "العفو! أنا هنا دائماً لخدمتك."})

questions = {
    "ما اسمك؟": "أنا مساعد أمني ذكي، دُرِّبت على فحص الثغرات والشبكات.",
    "من أنت؟": "أنا وكيل أمني مدرب محلياً، أساعدك في الفحص والتحليل.",
    "ما هي عاصمة فرنسا؟": "باريس.",
    "ما هي عاصمة مصر؟": "القاهرة.",
    "ما هي عاصمة السعودية؟": "الرياض.",
    "كم يساوي 2+2؟": "4.",
    "كم يساوي 5×6؟": "30.",
    "ما هو لون السماء؟": "أزرق في النهار.",
    "ما هو يوم الجمعة؟": "آخر أيام الأسبوع.",
}
for q, a in questions.items():
    scenarios.append({"instruction": q, "response": a})

# 2. أسئلة أمنية (100)
security_q = {
    "ما هو nmap؟": "nmap أداة لفحص المنافذ والخدمات على الشبكة.",
    "ما هو nikto؟": "nikto أداة لفحص ثغرات الويب.",
    "ما هو nuclei؟": "nuclei أداة سريعة لفحص الثغرات بقوالب جاهزة.",
    "ما هو sqlmap؟": "sqlmap أداة لكشف واستغلال ثغرات SQL Injection.",
    "ما هو gobuster؟": "gobuster أداة للبحث عن المسارات المخفية في المواقع.",
    "ما هي ثغرة SQL Injection؟": "ثغرة تسمح بحقن أوامر SQL في قاعدة البيانات.",
    "ما هي ثغرة XSS؟": "ثغرة تسمح بحقن جافاسكريبت في صفحات الويب.",
    "ما هي ثغرة SSRF؟": "ثغرة تسمح للسيرفر بإرسال طلبات لعناوين داخلية.",
    "ما هي ثغرة LFI؟": "ثغرة تسمح بقراءة ملفات محلية من السيرفر.",
    "ما هي ثغرة Zero-Day؟": "ثغرة غير معروفة للمطورين ولم يتم إصلاحها بعد.",
}
for q, a in security_q.items():
    for _ in range(10):
        scenarios.append({"instruction": q, "response": a})

# 3. اختيار الأدوات (100)
ports_tools = {
    21: ("FTP", "nmap -p 21 --script ftp-anon TARGET"),
    22: ("SSH", "nmap -p 22 --script ssh-auth-methods TARGET"),
    23: ("Telnet", "nmap -p 23 -sV TARGET"),
    25: ("SMTP", "nmap -p 25 --script smtp-enum-users TARGET"),
    53: ("DNS", "nmap -p 53 --script dns-zone-transfer TARGET"),
    80: ("HTTP", "nikto -h http://TARGET && nuclei -u http://TARGET"),
    110: ("POP3", "nmap -p 110 -sV TARGET"),
    143: ("IMAP", "nmap -p 143 -sV TARGET"),
    443: ("HTTPS", "nikto -h https://TARGET"),
    445: ("SMB", "nmap -p 445 --script smb-vuln-ms17-010 TARGET"),
    3306: ("MySQL", "nmap -p 3306 --script mysql-info TARGET"),
    3389: ("RDP", "nmap -p 3389 --script rdp-enum-encryption TARGET"),
    5432: ("PostgreSQL", "nmap -p 5432 --script pgsql-brute TARGET"),
    6379: ("Redis", "redis-cli -h TARGET ping"),
    8080: ("HTTP-Alt", "nikto -h http://TARGET:8080"),
    8443: ("HTTPS-Alt", "nikto -h https://TARGET:8443"),
    27017: ("MongoDB", "nmap -p 27017 --script mongodb-info TARGET"),
}
for port, (service, cmd) in ports_tools.items():
    instrs = [
        f"وجدت منفذ {port} مفتوحاً. ماذا أفعل؟",
        f"المنفذ {port} يبدو مفتوحاً. ما الخطوة التالية؟",
        f"كيف أفحص خدمة {service} على المنفذ {port}؟",
        f"المنفذ {port} ({service}) مفتوح، أعطني أمر الفحص.",
    ]
    for instr in instrs:
        scenarios.append({
            "instruction": instr,
            "response": json.dumps({"thought": f"المنفذ {port} يخدم {service}، سأفحصه.", "command": cmd}, ensure_ascii=False)
        })

# 4. التخطيط (100)
plans = [
    ("أريد فحص موقع scanme.nmap.org. ضع خطة.", "1. nmap -p- scanme.nmap.org\n2. nikto -h http://scanme.nmap.org\n3. nuclei -u http://scanme.nmap.org"),
    ("كيف أفحص شبكة محلية؟", "1. nmap -sn 192.168.1.0/24 لاكتشاف الأجهزة\n2. nmap -sV -p- لكل جهاز"),
    ("لا أعرف شيئاً عن الهدف. ماذا أفعل؟", "1. nmap -F TARGET للفحص السريع\n2. nmap -sV -p- TARGET للفحص الشامل"),
    ("كيف أكتشف ثغرة Zero-Day؟", "1. فحص سلوك التطبيق\n2. مقارنة الاستجابات المختلفة\n3. استخدام fuzzing"),
]
for p, a in plans:
    for _ in range(25):
        scenarios.append({"instruction": p, "response": a})

# 5. التعامل مع الفشل (100)
failures = [
    ("nmap لم يجد شيئاً. ماذا أفعل؟", "سأجرب nmap -p- -Pn لفحص كل المنافذ وتجاوز الفلترة."),
    ("nikto لم يجد شيئاً. ماذا الآن؟", "سأجرب nuclei و gobuster للبحث عن مسارات مخفية."),
    ("استنفدت كل الأدوات. هل أستسلم؟", "لا أستسلم. سأجرب sqlmap و dalfox و ffuf."),
    ("الأداة غير مثبتة. ماذا أفعل؟", "سأثبتها بـ apt-get install أو pip install."),
]
for f, a in failures:
    for _ in range(25):
        scenarios.append({"instruction": f, "response": a})

# خلط عشوائي وحفظ
random.shuffle(scenarios)
print(f"✅ تم توليد {len(scenarios)} سيناريو")

with open('train_data.json', 'w', encoding='utf-8') as f:
    json.dump(scenarios, f, ensure_ascii=False, indent=2)
