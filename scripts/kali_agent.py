import subprocess, json, re, os, sys
from pathlib import Path
BASE=Path(__file__).resolve().parent.parent
MODEL_PATH=BASE/"model"/"checkpoints"/"model.pt"
sys.path.insert(0,str(BASE/"scripts"))
from inference import load, generate

def parse_tool_call(text):
    m=re.search(r"<tool_call>\\s*(\\{.*?\\})\\s*</tool_call>",text,re.DOTALL)
    if not m: return None
    try: return json.loads(m.group(1))
    except: return None

def execute_tool(call):
    name=call.get("name"); a=call.get("arguments",{}); ip=a.get("target_ip","")
    if name=="sara_audit": cmd=["sara","audit",ip,a.get("username","admin"),"system"]
    elif name=="sara_cve": cmd=["sara","cve",ip]
    elif name=="nmap_scan": cmd=["nmap","-sV","-p","22,8728,8291",ip]
    elif name=="mikrotikapi_scan": cmd=["mikrotikapi-bf","-t",ip,"--scan-cve"]
    else: return f"أداة غير معروفة: {name}"
    try: return subprocess.check_output(cmd,stderr=subprocess.STDOUT,timeout=300,text=True)
    except Exception as e: return f"خطأ: {e}"

def main():
    if not MODEL_PATH.exists():
        print(f"النموذج غير موجود: {MODEL_PATH}")
        return
    print("تحميل النموذج...")
    model,tok=load(str(MODEL_PATH))
    print("جاهز. اكتب خروج للإنهاء.\\n")
    while True:
        try: q=input("أنت: ").strip()
        except: break
        if not q or q in ("خروج","exit","quit"): break
        print("أفكر...")
        resp=generate(model,tok,q)
        print(f"النموذج: {resp}\\n")
        call=parse_tool_call(resp)
        if call:
            print(f"تنفيذ: {call['name']}")
            result=execute_tool(call)
            print(f"النتيجة:\\n{result[:3000]}\\n")

if __name__=="__main__": main()
