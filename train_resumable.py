import os, json, time, sys, requests
from datasets import load_dataset
from transformers import AutoModelForCausalLM, AutoTokenizer, TrainingArguments, Trainer, DataCollatorForLanguageModeling, TrainerCallback
from peft import LoraConfig, get_peft_model, PeftModel
import torch

MODEL_ID = "Qwen/Qwen2.5-1.5B-Instruct"
MAX_STEPS_PER_RUN = 80
MAX_RUNTIME_HOURS = 5.0
TOTAL_STEPS = 240
CHECKPOINT_DIR = "./checkpoints"
STATE_FILE = "./training_state.json"
START_TIME = time.time()

if os.path.exists(STATE_FILE):
    with open(STATE_FILE) as f: state = json.load(f)
else:
    state = {"run": 0, "steps_done": 0, "finished": False}

if state["finished"]: sys.exit(0)

state["run"] += 1
print(f"🚀 الجلسة {state['run']} - {state['steps_done']}/{TOTAL_STEPS}")

class TimeLimit(TrainerCallback):
    def on_step_end(self, args, s, control, **kw):
        if (time.time() - START_TIME) / 3600 > MAX_RUNTIME_HOURS:
            control.should_training_stop = True

print(f"⏳ تحميل النموذج: {MODEL_ID}...")
tokenizer = AutoTokenizer.from_pretrained(MODEL_ID)
if tokenizer.pad_token is None: tokenizer.pad_token = tokenizer.eos_token

resume = os.path.exists(os.path.join(CHECKPOINT_DIR, "adapter_config.json"))

if resume:
    print("📥 استئناف...")
    base = AutoModelForCausalLM.from_pretrained(MODEL_ID, torch_dtype=torch.float32)
    model = PeftModel.from_pretrained(base, CHECKPOINT_DIR, is_trainable=True)
else:
    print("🆕 بداية جديدة...")
    model = AutoModelForCausalLM.from_pretrained(MODEL_ID, torch_dtype=torch.float32)
    model = get_peft_model(model, LoraConfig(r=8, lora_alpha=16, target_modules=["q_proj","v_proj"], lora_dropout=0.05, bias="none", task_type="CAUSAL_LM"))

model.print_trainable_parameters()

ds = load_dataset('json', data_files='train_data.json', split='train')
def fmt(ex):
    text = f"<|im_start|>user\n{ex['instruction']}<|im_end|>\n<|im_start|>assistant\n{ex['response']}<|im_end|>"
    return tokenizer(text, truncation=True, padding="max_length", max_length=256)
ds = ds.map(fmt, remove_columns=["instruction", "response"])

steps_this = min(MAX_STEPS_PER_RUN, TOTAL_STEPS - state["steps_done"])

# إعدادات المعالج (CPU)
args = TrainingArguments(
    output_dir="./current", max_steps=steps_this,
    per_device_train_batch_size=1, gradient_accumulation_steps=4,
    learning_rate=1e-4, logging_steps=2, save_strategy="no",
    use_cpu=True, fp16=False, bf16=False, optim="adamw_torch", report_to="none",
)
trainer = Trainer(model=model, args=args, train_dataset=ds,
    data_collator=DataCollatorForLanguageModeling(tokenizer=tokenizer, mlm=False),
    callbacks=[TimeLimit()])
trainer.train()

model.save_pretrained(CHECKPOINT_DIR); tokenizer.save_pretrained(CHECKPOINT_DIR)

state["steps_done"] += steps_this
if state["steps_done"] >= TOTAL_STEPS:
    state["finished"] = True
    merged = model.merge_and_unload()
    merged.save_pretrained("./final_model"); tokenizer.save_pretrained("./final_model")

with open(STATE_FILE, "w") as f: json.dump(state, f, indent=2)

# تشغيل الجلسة التالية
if not state["finished"]:
    gh_token = os.environ.get("PAT_TOKEN")
    if gh_token:
        requests.post("https://api.github.com/repos/sdxdxa56-design/sssss/actions/workflows/train.yml/dispatches",
            headers={"Authorization": f"token {gh_token}", "Accept": "application/vnd.github.v3+json"},
            json={"ref": "main"}, timeout=30)
