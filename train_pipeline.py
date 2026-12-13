import os, json, time
from datasets import load_dataset
from transformers import (
    AutoModelForCausalLM, AutoTokenizer, TrainingArguments, Trainer,
    DataCollatorForLanguageModeling, TrainerCallback
)
from peft import LoraConfig, get_peft_model
import torch
from huggingface_hub import login

# العودة إلى 1.5B ليعمل على GitHub
MODEL_ID = "Qwen/Qwen2.5-1.5B-Instruct"
HF_REPO_ID = "sdxdxa56/ddddd"
HF_TOKEN = os.getenv("HF_TOKEN")
STAGE_FILE = "./training_stage.json"
CHECKPOINT_DIR = "./checkpoints"
START_TIME = time.time()

STAGES = {
    "chat": {"data_file": "train_data_chat.json", "steps": 500},
    "security": {"data_file": "train_data_security.json", "steps": 500}
}

if os.path.exists(STAGE_FILE):
    with open(STAGE_FILE) as f: stage_state = json.load(f)
else:
    stage_state = {"current_stage": "chat", "steps_done_in_stage": 0, "all_finished": False}

if stage_state["all_finished"]:
    print("✅ اكتملت جميع مراحل التدريب."); exit(0)

current_stage = stage_state["current_stage"]
stage_info = STAGES[current_stage]
data_file = stage_info["data_file"]
total_steps = stage_info["steps"]
steps_done = stage_state["steps_done_in_stage"]
steps_remaining = total_steps - steps_done

print(f"🚀 الطابور: {current_stage} | التقدم: {steps_done}/{total_steps}")

if HF_TOKEN: login(token=HF_TOKEN)

class TimeoutCallback(TrainerCallback):
    def __init__(self, max_hours=5.5):
        self.max_seconds = max_hours * 3600; self.start_time = time.time()
    def on_step_end(self, args, state, control, **kwargs):
        if time.time() - self.start_time > self.max_seconds:
            control.should_save = True; control.should_training_stop = True
        return control

print("⏳ تحميل النموذج 1.5B...")
tokenizer = AutoTokenizer.from_pretrained(MODEL_ID)
if tokenizer.pad_token is None: tokenizer.pad_token = tokenizer.eos_token

# تحميل عادي بدون 4-bit
model = AutoModelForCausalLM.from_pretrained(MODEL_ID, torch_dtype=torch.float32)
model = get_peft_model(model, LoraConfig(r=8, lora_alpha=16, target_modules=["q_proj","v_proj"], lora_dropout=0.05, bias="none", task_type="CAUSAL_LM"))

print(f"📚 تحميل البيانات من: {data_file}")
dataset = load_dataset('json', data_files=data_file, split='train')
def format_data(example):
    text = f"<|im_start|>user\n{example['instruction']}<|im_end|>\n<|im_start|>assistant\n{example['response']}<|im_end|>"
    return tokenizer(text, truncation=True, padding="max_length", max_length=256)
dataset = dataset.map(format_data, remove_columns=["instruction", "response"])

args = TrainingArguments(
    output_dir=CHECKPOINT_DIR, max_steps=min(steps_remaining, 100),
    per_device_train_batch_size=1, gradient_accumulation_steps=4,
    learning_rate=2e-4, logging_steps=5, save_strategy="steps", save_steps=50,
    push_to_hub=True, hub_model_id=HF_REPO_ID, hub_strategy="checkpoint",
    use_cpu=True, fp16=False, bf16=False, optim="adamw_torch", report_to="none"
)

trainer = Trainer(
    model=model, args=args, train_dataset=dataset,
    data_collator=DataCollatorForLanguageModeling(tokenizer=tokenizer, mlm=False),
    callbacks=[TimeoutCallback(max_hours=5.5)]
)

resume_checkpoint = None
if os.path.isdir(CHECKPOINT_DIR):
    checkpoints = [d for d in os.listdir(CHECKPOINT_DIR) if d.startswith("checkpoint-")]
    if checkpoints: resume_checkpoint = os.path.join(CHECKPOINT_DIR, max(checkpoints, key=lambda x: int(x.split("-")[-1])))

print("🚀 بدء التدريب...")
trainer.train(resume_from_checkpoint=resume_checkpoint)

steps_this_run = 100
stage_state["steps_done_in_stage"] += steps_this_run

if stage_state["steps_done_in_stage"] >= total_steps:
    print(f"✅ اكتمل الطابور: {current_stage}")
    if current_stage == "chat":
        stage_state["current_stage"] = "security"; stage_state["steps_done_in_stage"] = 0
    else:
        stage_state["all_finished"] = True

with open(STAGE_FILE, "w") as f: json.dump(stage_state, f)
print(f"✅ انتهت الجلسة. التقدم: {stage_state['steps_done_in_stage']}/{STAGES[stage_state['current_stage']]['steps'] if not stage_state['all_finished'] else 'N/A'}")
