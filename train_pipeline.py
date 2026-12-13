import os, json, time
from datasets import load_dataset
from transformers import (
    AutoModelForCausalLM, AutoTokenizer, TrainingArguments, Trainer,
    DataCollatorForLanguageModeling, TrainerCallback, BitsAndBytesConfig
)
from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training
import torch
from huggingface_hub import login

# --- الإعدادات الأساسية ---
MODEL_ID = "Qwen/Qwen2.5-7B-Instruct"
HF_REPO_ID = "sdxdxa56/ddddd"
HF_TOKEN = os.getenv("HF_TOKEN")
STAGE_FILE = "./training_stage.json"
CHECKPOINT_DIR = "./checkpoints"
START_TIME = time.time()

# --- تعريف الطوابير (المراحل) ---
STAGES = {
    "chat": {
        "data_file": "train_data_chat.json",
        "steps": 2000,
        "description": "تدريب المحادثة الأساسية"
    },
    "security": {
        "data_file": "train_data_security.json",
        "steps": 3000,
        "description": "تدريب الأمن السيبراني"
    },
    "dialects": {
        "data_file": "train_data_dialects.json",
        "steps": 2000,
        "description": "تدريب اللهجات العربية"
    },
    "planning": {
        "data_file": "train_data_planning.json",
        "steps": 1000,
        "description": "تدريب التخطيط والتصرف الحر"
    }
}

# --- إدارة حالة الطابور ---
if os.path.exists(STAGE_FILE):
    with open(STAGE_FILE) as f:
        stage_state = json.load(f)
else:
    stage_state = {"current_stage": "chat", "steps_done_in_stage": 0, "all_finished": False}

if stage_state["all_finished"]:
    print("✅ اكتملت جميع مراحل التدريب.")
    exit(0)

current_stage = stage_state["current_stage"]
stage_info = STAGES[current_stage]
data_file = stage_info["data_file"]
total_steps = stage_info["steps"]
steps_done = stage_state["steps_done_in_stage"]
steps_remaining = total_steps - steps_done

print(f"🚀 الطابور الحالي: {current_stage} ({stage_info['description']})")
print(f"📊 التقدم: {steps_done}/{total_steps} خطوة")

# --- تسجيل الدخول إلى Hugging Face ---
if HF_TOKEN:
    login(token=HF_TOKEN)
else:
    print("⚠️ تحذير: HF_TOKEN غير موجود. لن يتم رفع النقاط إلى Hugging Face.")

# --- Callback لإيقاف التدريب قبل 6 ساعات ---
class TimeoutCallback(TrainerCallback):
    def __init__(self, max_hours=5.5):
        self.max_seconds = max_hours * 3600
        self.start_time = time.time()
    def on_step_end(self, args, state, control, **kwargs):
        if time.time() - self.start_time > self.max_seconds:
            print("⏰ إيقاف آمن للحفظ قبل انتهاء وقت GitHub...")
            control.should_save = True
            control.should_training_stop = True
        return control

# --- تحميل النموذج والمجموز ---
print(f"⏳ [1] تحميل النموذج {MODEL_ID} (4-bit QLoRA)...")
tokenizer = AutoTokenizer.from_pretrained(MODEL_ID, trust_remote_code=True)
if tokenizer.pad_token is None:
    tokenizer.pad_token = tokenizer.eos_token

bnb_config = BitsAndBytesConfig(
    load_in_4bit=True, bnb_4bit_use_double_quant=True,
    bnb_4bit_quant_type="nf4", bnb_4bit_compute_dtype=torch.bfloat16
)

model = AutoModelForCausalLM.from_pretrained(MODEL_ID, quantization_config=bnb_config, device_map="auto", trust_remote_code=True)
model = prepare_model_for_kbit_training(model)

lora_config = LoraConfig(
    r=16, lora_alpha=32,
    target_modules=["q_proj", "k_proj", "v_proj", "o_proj"],
    lora_dropout=0.05, bias="none", task_type="CAUSAL_LM"
)
model = get_peft_model(model, lora_config)

# --- تحميل البيانات الخاصة بالطابور الحالي ---
print(f"📚 [2] تحميل البيانات من: {data_file}")
dataset = load_dataset('json', data_files=data_file, split='train')
def format_data(example):
    text = f"<|im_start|>user\n{example['instruction']}<|im_end|>\n<|im_start|>assistant\n{example['response']}<|im_end|>"
    return tokenizer(text, truncation=True, padding="max_length", max_length=256)
dataset = dataset.map(format_data, remove_columns=["instruction", "response"])

# --- إعدادات التدريب ---
args = TrainingArguments(
    output_dir=CHECKPOINT_DIR,
    max_steps=min(steps_remaining, 250), # سندرب 250 خطوة كحد أقصى في الجلسة
    per_device_train_batch_size=1,
    gradient_accumulation_steps=8,
    learning_rate=2e-4,
    logging_steps=5,
    save_strategy="steps",
    save_steps=50,
    save_total_limit=2,
    push_to_hub=True,
    hub_model_id=HF_REPO_ID,
    hub_strategy="checkpoint",
    fp16=False, bf16=True, optim="paged_adamw_8bit",
    report_to="none", remove_unused_columns=False
)

trainer = Trainer(
    model=model, args=args, train_dataset=dataset,
    data_collator=DataCollatorForLanguageModeling(tokenizer=tokenizer, mlm=False),
    callbacks=[TimeoutCallback(max_hours=5.5)]
)

# --- البحث عن نقطة تفتيش للاستئناف ---
resume_checkpoint = None
if os.path.isdir(CHECKPOINT_DIR):
    checkpoints = [d for d in os.listdir(CHECKPOINT_DIR) if d.startswith("checkpoint-")]
    if checkpoints:
        latest = max(checkpoints, key=lambda x: int(x.split("-")[-1]))
        resume_checkpoint = os.path.join(CHECKPOINT_DIR, latest)
        print(f"📥 استئناف من: {resume_checkpoint}")

# --- بدء التدريب ---
print("🚀 [3] بدء التدريب...")
trainer.train(resume_from_checkpoint=resume_checkpoint)

# --- تحديث حالة الطابور بعد الجلسة ---
steps_this_run = 250 # افترضنا أننا دربنا 250 خطوة
stage_state["steps_done_in_stage"] += steps_this_run

if stage_state["steps_done_in_stage"] >= total_steps:
    print(f"✅ اكتمل الطابور: {current_stage}")
    # الانتقال إلى الطابور التالي
    stage_order = ["chat", "security", "dialects", "planning"]
    current_index = stage_order.index(current_stage)
    if current_index + 1 < len(stage_order):
        stage_state["current_stage"] = stage_order[current_index + 1]
        stage_state["steps_done_in_stage"] = 0
        print(f"➡️ الانتقال إلى الطابور: {stage_state['current_stage']}")
    else:
        stage_state["all_finished"] = True
        print("🎉 اكتملت جميع الطوابير!")

with open(STAGE_FILE, "w") as f:
    json.dump(stage_state, f)

print(f"✅ انتهت الجلسة. التقدم الحالي: {stage_state['steps_done_in_stage']}/{STAGES[stage_state['current_stage']]['steps'] if not stage_state['all_finished'] else 'N/A'}")
