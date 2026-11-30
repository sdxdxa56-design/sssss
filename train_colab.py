import json, os, subprocess
from pathlib import Path
import torch, torch.nn as nn, torch.nn.functional as F
from torch.utils.data import Dataset, DataLoader
from tokenizers import Tokenizer, models, trainers, pre_tokenizers

VOCAB_SIZE=4096; MAX_LEN=256; D_MODEL=256; N_LAYERS=6; N_HEADS=8; D_FF=1024
BATCH_SIZE=4; LR=3e-4; EPOCHS=30
DEVICE = "cuda" if torch.cuda.is_available() else "cpu"
OUT_DIR = Path("model/checkpoints"); OUT_DIR.mkdir(parents=True, exist_ok=True)

class CausalSelfAttention(nn.Module):
    def __init__(self,d_model,n_heads,max_len):
        super().__init__()
        self.n_heads=n_heads; self.d_model=d_model; self.head_dim=d_model//n_heads
        self.qkv=nn.Linear(d_model,3*d_model); self.proj=nn.Linear(d_model,d_model)
        self.register_buffer("mask",torch.tril(torch.ones(max_len,max_len)).view(1,1,max_len,max_len))
    def forward(self,x):
        B,T,C=x.shape
        qkv=self.qkv(x).view(B,T,3,self.n_heads,self.head_dim).permute(2,0,3,1,4)
        q,k,v=qkv[0],qkv[1],qkv[2]
        att=(q@k.transpose(-2,-1))*(self.head_dim**-0.5)
        att=att.masked_fill(self.mask[:,:,:T,:T]==0,float("-inf"))
        return self.proj((F.softmax(att,dim=-1)@v).transpose(1,2).contiguous().view(B,T,C))

class Block(nn.Module):
    def __init__(self,d_model,n_heads,d_ff,max_len):
        super().__init__()
        self.ln1=nn.LayerNorm(d_model); self.attn=CausalSelfAttention(d_model,n_heads,max_len)
        self.ln2=nn.LayerNorm(d_model); self.mlp=nn.Sequential(nn.Linear(d_model,d_ff),nn.GELU(),nn.Linear(d_ff,d_model))
    def forward(self,x):
        x=x+self.attn(self.ln1(x)); return x+self.mlp(self.ln2(x))

class MiniGPT(nn.Module):
    def __init__(self,vocab_size,d_model=256,n_layers=6,n_heads=8,d_ff=1024,max_len=256):
        super().__init__()
        self.tok_emb=nn.Embedding(vocab_size,d_model); self.pos_emb=nn.Embedding(max_len,d_model)
        self.blocks=nn.ModuleList([Block(d_model,n_heads,d_ff,max_len) for _ in range(n_layers)])
        self.ln_f=nn.LayerNorm(d_model); self.head=nn.Linear(d_model,vocab_size,bias=False)
        self.head.weight=self.tok_emb.weight
    def forward(self,idx,targets=None):
        B,T=idx.shape; pos=torch.arange(T,device=idx.device).unsqueeze(0)
        x=self.tok_emb(idx)+self.pos_emb(pos)
        for b in self.blocks: x=b(x)
        logits=self.head(self.ln_f(x))
        loss=None
        if targets is not None: loss=F.cross_entropy(logits.view(-1,logits.size(-1)),targets.view(-1),ignore_index=-100)
        return logits,loss

print("[1] تحميل البيانات...")
texts=[]
with open("data/trajectories.jsonl",encoding="utf-8") as f:
    for line in f:
        if line.strip():
            it=json.loads(line)
            texts.append(f"<|user|>{it['user']}<|end|><|assistant|>{it['assistant']}<|end|>")
print(f"    {len(texts)} مثال")

print("[2] Tokenizer...")
tok=Tokenizer(models.BPE())
tok.pre_tokenizer=pre_tokenizers.ByteLevel(add_prefix_space=False)
specials=["<pad>","<unk>","<bos>","<eos>","<|user|>","<|assistant|>","<|end|>"]
tok.train_from_iterator(texts,trainers.BpeTrainer(vocab_size=VOCAB_SIZE,special_tokens=specials))
tok.save(str(OUT_DIR/"tokenizer.json"))
asst_id=tok.token_to_id("<|assistant|>")

samples=[]
for t in texts:
    ids=tok.encode(t).ids[:MAX_LEN]
    apos=ids.index(asst_id) if asst_id in ids else 0
    samples.append((ids,apos))

class DS(Dataset):
    def __init__(self,s): self.s=s
    def __len__(self): return len(self.s)
    def __getitem__(self,i):
        ids,apos=self.s[i]
        x=torch.tensor(ids[:-1],dtype=torch.long); y=torch.tensor(ids[1:],dtype=torch.long)
        if apos>0: y[:apos-1]=-100
        if len(x)<MAX_LEN-1:
            pad=MAX_LEN-1-len(x)
            x=F.pad(x,(0,pad),value=0); y=F.pad(y,(0,pad),value=-100)
        return x,y

dl=DataLoader(DS(samples),batch_size=BATCH_SIZE,shuffle=True)
print("[3] النموذج...")
model=MiniGPT(tok.get_vocab_size(),D_MODEL,N_LAYERS,N_HEADS,D_FF,MAX_LEN).to(DEVICE)
print(f"    {sum(p.numel() for p in model.parameters())/1e6:.2f}M معامل")
opt=torch.optim.AdamW(model.parameters(),lr=LR)

print(f"[4] التدريب على {DEVICE}...")
for ep in range(EPOCHS):
    model.train(); total=0
    for x,y in dl:
        x,y=x.to(DEVICE),y.to(DEVICE)
        _,loss=model(x,y)
        opt.zero_grad(); loss.backward(); opt.step()
        total+=loss.item()
    print(f"    Epoch {ep+1}/{EPOCHS}  loss={total/len(dl):.4f}")
    if (ep+1)%10==0:
        torch.save({"model_state_dict":model.state_dict(),"config":{"vocab_size":tok.get_vocab_size(),"d_model":D_MODEL,"n_layers":N_LAYERS,"n_heads":N_HEADS,"d_ff":D_FF,"max_len":MAX_LEN}}, str(OUT_DIR/"model.pt"))

torch.save({"model_state_dict":model.state_dict(),"config":{"vocab_size":tok.get_vocab_size(),"d_model":D_MODEL,"n_layers":N_LAYERS,"n_heads":N_HEADS,"d_ff":D_FF,"max_len":MAX_LEN}}, str(OUT_DIR/"model.pt"))
print("[5] تم حفظ النموذج")

GH_TOKEN=os.environ.get("GH_TOKEN","")
if GH_TOKEN:
    print("[6] رفع إلى GitHub...")
    subprocess.run(["git","config","user.email","colab@trainer.local"])
    subprocess.run(["git","config","user.name","Colab Trainer"])
    subprocess.run(["git","add","model/","data/"])
    subprocess.run(["git","commit","-m","Train model"])
    subprocess.run(["git","push",f"https://{GH_TOKEN}@github.com/sdxdxa56-design/sssss.git","main"])
    print("[7] تم الرفع")
