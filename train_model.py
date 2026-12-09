import os
from datasets import load_dataset
from transformers import AutoModelForCausalLM, AutoTokenizer, TrainingArguments, Trainer, DataCollatorForLanguageModeling
from peft import LoraConfig, get_peft_model
import torch

model_id = "Qwen/Qwen2.5-0.5B-Instruct"
print(f"⏳ تحميل {model_id}...")
tokenizer = AutoTokenizer.from_pretrained(model_id)
model = AutoModelForCausalLM.from_pretrained(model_id, torch_dtype=torch.float16)

peft_config = LoraConfig(r=8, lora_alpha=16, target_modules=["q_proj", "v_proj"], lora_dropout=0.05, bias="none", task_type="CAUSAL_LM")
model = get_peft_model(model, peft_config)

dataset = load_dataset('json', data_files='train_data.json', split='train')
def format_data(example):
    text = f"<|im_start|>user\n{example['instruction']}<|im_end|>\n<|im_start|>assistant\n{example['response']}<|im_end|>"
    return tokenizer(text, truncation=True, padding="max_length", max_length=256)
dataset = dataset.map(format_data, remove_columns=["instruction", "response"])

training_args = TrainingArguments(output_dir="./checkpoints", num_train_epochs=5, per_device_train_batch_size=1, gradient_accumulation_steps=4, learning_rate=2e-4, save_strategy="no", fp16=True)
trainer = Trainer(model=model, args=training_args, train_dataset=dataset, data_collator=DataCollatorForLanguageModeling(tokenizer=tokenizer, mlm=False))
trainer.train()

merged = model.merge_and_unload()
merged.save_pretrained("./merged_agent")
tokenizer.save_pretrained("./merged_agent")
print("✅ تم الدمج والحفظ")
