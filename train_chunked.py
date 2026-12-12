import os, time, json
from datasets import load_dataset
from transformers import (
    AutoModelForCausalLM, AutoTokenizer, TrainingArguments, Trainer,
    DataCollatorForLanguageModeling, TrainerCallback, BitsAndBytesConfig
)
from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training
import torch
from huggingface_hub import login

# إعدادات
MODEL_ID = "Qwen/Qwen2.5-7B-Instruct"
HF_REPO_ID = "sdxdxa56/ddddd"
HF_TOKEN = os.getenv("HF_TOKEN")
CHECKPOINT_DIR = "./checkpoints"
STATE_FILE = "./training_state.json"
START_TIME = time.time()

if os.path.exists(STATE_FILE):
    with open(STATE_FILE) as f: state = json.load(f)
else: state = {"finished": False}

if state["finished"]:
    print("✅ التدريب مكتمل."); exit(0)

if HF_TOKEN: login(token=HF_TOKEN)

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

print(f"⏳ [1] تحميل النموذج {MODEL_ID} (4-bit QLoRA)...")
tokenizer = AutoTokenizer.from_pretrained(MODEL_ID, trust_remote_code=True)
if tokenizer.pad_token is None: tokenizer.pad_token = tokenizer.eos_token

bnb_config = BitsAndBytesConfig(
    load_in_4bit=True, bnb_4bit_use_double_quant=True,
    bnb_4bit_quant_type="nf4", bnb_4bit_compute_dtype=torch.bfloat16
)

model = AutoModelForCausalLM.from_pretrained(MODEL_ID, quantization_config=bnb_config, device_map="auto", trust_remote_code=True)
model = prepare_model_for_kbit_training(model)

lora_config = LoraConfig(r=16, lora_alpha=32, target_modules=["q_proj", "k_proj", "v_proj", "o_proj"], lora_dropout=0.05, bias="none", task_type="CAUSAL_LM")
model = get_peft_model(model, lora_config)

print("📚 [2] تحميل البيانات...")
dataset = load_dataset('json', data_files='train_data.json', split='train')
def format_data(example):
    text = f"<|im_start|>user\n{example['instruction']}<|im_end|>\n<|im_start|>assistant\n{example['response']}<|im_end|>"
    return tokenizer(text, truncation=True, padding="max_length", max_length=256)
dataset = dataset.map(format_data, remove_columns=["instruction", "response"])

args = TrainingArguments(
    output_dir=CHECKPOINT_DIR,
    num_train_epochs=5,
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

resume_checkpoint = None
if os.path.isdir(CHECKPOINT_DIR):
    checkpoints = [d for d in os.listdir(CHECKPOINT_DIR) if d.startswith("checkpoint-")]
    if checkpoints:
        latest = max(checkpoints, key=lambda x: int(x.split("-")[-1]))
        resume_checkpoint = os.path.join(CHECKPOINT_DIR, latest)
        print(f"📥 استئناف من: {resume_checkpoint}")

print("🚀 [3] بدء التدريب...")
trainer.train(resume_from_checkpoint=resume_checkpoint)

state["finished"] = True
with open(STATE_FILE, "w") as f: json.dump(state, f)
print("✅ انتهت الجلسة.")
