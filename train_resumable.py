import os, json, time, sys, requests
from datasets import load_dataset
from transformers import AutoModelForCausalLM, AutoTokenizer, TrainingArguments, Trainer, DataCollatorForLanguageModeling, BitsAndBytesConfig, TrainerCallback
from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training, PeftModel
import torch

# ========= الإعدادات =========
MODEL_ID = "Qwen/Qwen2.5-1.5B-Instruct"   # أو 3B أو 7B (غيّر السطر فقط)
MAX_STEPS_PER_RUN = 80                     # خطوات لكل جلسة
MAX_RUNTIME_HOURS = 5.0                    # حد الأمان (أقل من 6h)
TOTAL_STEPS = 240                          # إجمالي الخطوات المطلوبة
CHECKPOINT_DIR = "./checkpoints"
STATE_FILE = "./training_state.json"
START_TIME = time.time()
# =================================

if os.path.exists(STATE_FILE):
    with open(STATE_FILE) as f: state = json.load(f)
    print(f"📂 استئناف: {state}")
else:
    state = {"run": 0, "steps_done": 0, "finished": False}

if state["finished"]:
    print("✅ التدريب مكتمل بالفعل!"); sys.exit(0)

state["run"] += 1
print(f"🚀 الجلسة {state['run']} - {state['steps_done']}/{TOTAL_STEPS}")

class TimeLimit(TrainerCallback):
    def on_step_end(self, args, s, control, **kw):
        if (time.time() - START_TIME) / 3600 > MAX_RUNTIME_HOURS:
            print(f"⏰ تجاوز {MAX_RUNTIME_HOURS}h - إيقاف"); control.should_training_stop = True

print(f"⏳ تحميل النموذج: {MODEL_ID}...")
tokenizer = AutoTokenizer.from_pretrained(MODEL_ID)
if tokenizer.pad_token is None: tokenizer.pad_token = tokenizer.eos_token

bnb = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_use_double_quant=True, bnb_4bit_quant_type="nf4", bnb_4bit_compute_dtype=torch.bfloat16)
resume = os.path.exists(os.path.join(CHECKPOINT_DIR, "adapter_config.json"))

if resume:
    print("📥 استئناف من checkpoint...")
    base = AutoModelForCausalLM.from_pretrained(MODEL_ID, quantization_config=bnb, device_map="auto")
    model = PeftModel.from_pretrained(base, CHECKPOINT_DIR, is_trainable=True)
    model = prepare_model_for_kbit_training(model)
else:
    print("🆕 بداية جديدة...")
    model = AutoModelForCausalLM.from_pretrained(MODEL_ID, quantization_config=bnb, device_map="auto")
    model = prepare_model_for_kbit_training(model)
    model = get_peft_model(model, LoraConfig(r=8, lora_alpha=16, target_modules=["q_proj","v_proj"], lora_dropout=0.05, bias="none", task_type="CAUSAL_LM"))

model.gradient_checkpointing_enable()
model.print_trainable_parameters()

print("📚 تحميل البيانات...")
ds = load_dataset('json', data_files='train_data.json', split='train')
def fmt(ex):
    text = f"<|im_start|>user\n{ex['instruction']}<|im_end|>\n<|im_start|>assistant\n{ex['response']}<|im_end|>"
    return tokenizer(text, truncation=True, padding="max_length", max_length=256)
ds = ds.map(fmt, remove_columns=["instruction", "response"])

steps_this = min(MAX_STEPS_PER_RUN, TOTAL_STEPS - state["steps_done"])
print(f"🎯 سندرب {steps_this} خطوة في هذه الجلسة")

args = TrainingArguments(
    output_dir="./current", max_steps=steps_this,
    per_device_train_batch_size=1, gradient_accumulation_steps=4,
    learning_rate=1e-4, logging_steps=2, save_strategy="no",
    fp16=False, bf16=True, optim="paged_adamw_8bit", report_to="none",
)
trainer = Trainer(model=model, args=args, train_dataset=ds,
    data_collator=DataCollatorForLanguageModeling(tokenizer=tokenizer, mlm=False),
    callbacks=[TimeLimit()])
trainer.train()

print("💾 حفظ checkpoint...")
model.save_pretrained(CHECKPOINT_DIR); tokenizer.save_pretrained(CHECKPOINT_DIR)

state["steps_done"] += steps_this
if state["steps_done"] >= TOTAL_STEPS:
    state["finished"] = True
    print("🎉 اكتمل التدريب! جاري دمج الأوزان...")
    merged = model.merge_and_unload()
    merged.save_pretrained("./final_model"); tokenizer.save_pretrained("./final_model")
    print("✅ تم الحفظ في ./final_model")

with open(STATE_FILE, "w") as f: json.dump(state, f, indent=2)
print(f"✅ الجلسة {state['run']} انتهت - {state['steps_done']}/{TOTAL_STEPS}")

# 🔥 التشغيل التلقائي للجلسة التالية
if not state["finished"]:
    print("🔄 جدولة الجلسة التالية تلقائياً...")
    gh_token = os.environ.get("PAT_TOKEN")
    if gh_token:
        try:
            r = requests.post(
                "https://api.github.com/repos/sdxdxa56-design/sssss/actions/workflows/train.yml/dispatches",
                headers={"Authorization": f"token {gh_token}", "Accept": "application/vnd.github.v3+json"},
                json={"ref": "main"}, timeout=30
            )
            print(f"✅ تم تشغيل الجلسة التالية (status: {r.status_code})")
        except Exception as e: print(f"⚠️ فشل: {e}")
