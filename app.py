import gradio as gr
import torch
import sys
sys.path.append('scripts')
try:
    from inference import load, generate
    model, tokenizer = load("model/checkpoints/model.pt")
    MODEL_LOADED = True
except Exception as e:
    print(f"Error loading model: {e}")
    MODEL_LOADED = False

def chat(message, history):
    if not MODEL_LOADED:
        return "عذراً، لم يتم تحميل النموذج."
    return generate(model, tokenizer, message)

demo = gr.ChatInterface(fn=chat, title="MikroTik Agent", description="وكيل الفحص")
if __name__ == "__main__": demo.launch()