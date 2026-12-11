import os, subprocess, requests
target = os.environ.get('TARGET')
chat_id = os.environ.get('CHAT_ID')
token = os.environ.get('BOT_TOKEN')

def send_msg(msg):
    requests.post(f'https://api.telegram.org/bot{token}/sendMessage', json={'chat_id': chat_id, 'text': msg, 'parse_mode': 'Markdown'})

send_msg(f"☁️ *بدء الفحص السحابي (GitHub)*\n🎯 الهدف: `{target}`\n\n⏳ جاري فحص المنافذ الأساسية...")

try:
    nmap_res = subprocess.run(f'nmap -F -Pn {target}', shell=True, capture_output=True, text=True).stdout
    send_msg(f"📊 *نتيجة الفحص:*\n```\n{nmap_res[:3500]}\n```")
except Exception as e:
    send_msg(f"❌ حدث خطأ أثناء الفحص: {e}")
