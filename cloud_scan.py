import os, subprocess, requests
target = os.environ.get('TARGET')
chat_id = os.environ.get('CHAT_ID')
token = os.environ.get('BOT_TOKEN')

def send_msg(msg):
    try:
        requests.post(f'https://api.telegram.org/bot{token}/sendMessage', json={'chat_id': chat_id, 'text': msg[:4000], 'parse_mode': 'Markdown'})
    except: pass

send_msg(f"☁️ *بدء الفحص السحابي العدواني (GitHub)*\n🎯 الهدف: `{target}`\n\n⏳ جاري فحص جميع المنافذ (1-65535) وتجاوز جدار الحماية...")

try:
    # فحص جميع المنافذ بسرعة عالية وتجاوز الـ Ping
    nmap_cmd = f"nmap -p- -Pn -T4 --min-rate 1000 --max-retries 1 {target}"
    nmap_res = subprocess.run(nmap_cmd, shell=True, capture_output=True, text=True, timeout=600).stdout
    
    # فحص الإصدارات للمنافذ المفتوحة فقط
    open_ports = []
    for line in nmap_res.split('\n'):
        if '/tcp' in line and 'open' in line:
            port = line.split('/')[0]
            open_ports.append(port)
            
    if open_ports:
        send_msg(f"✅ *تم العثور على منافذ مفتوحة:* {', '.join(open_ports)}\n\n⏳ جاري جلب إصدارات الخدمات...")
        ports_str = ",".join(open_ports)
        svc_res = subprocess.run(f"nmap -sV -Pn -p {ports_str} {target}", shell=True, capture_output=True, text=True, timeout=300).stdout
        send_msg(f"📊 *نتيجة الفحص السحابي:*\n```\n{svc_res[:3500]}\n```")
    else:
        send_msg(f"⚠️ *الراوتر يخفي نفسه تماماً.*\nلم يتم العثور على أي منافذ مفتوحة من السحابة.\nالنتيجة الخام:\n```\n{nmap_res[:2000]}\n```")

except Exception as e:
    send_msg(f"❌ حدث خطأ أثناء الفحص: {e}")
