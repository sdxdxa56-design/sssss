import torch, torch.nn as nn, torch.nn.functional as F
from tokenizers import Tokenizer
from pathlib import Path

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
    def __init__(self,vocab_size,d_model,n_layers,n_heads,d_ff,max_len):
        super().__init__()
        self.tok_emb=nn.Embedding(vocab_size,d_model); self.pos_emb=nn.Embedding(max_len,d_model)
        self.blocks=nn.ModuleList([Block(d_model,n_heads,d_ff,max_len) for _ in range(n_layers)])
        self.ln_f=nn.LayerNorm(d_model); self.head=nn.Linear(d_model,vocab_size,bias=False)
        self.head.weight=self.tok_emb.weight
    def forward(self,idx):
        B,T=idx.shape; pos=torch.arange(T).unsqueeze(0)
        x=self.tok_emb(idx)+self.pos_emb(pos)
        for b in self.blocks: x=b(x)
        return self.head(self.ln_f(x))

def load(model_path):
    ckpt=torch.load(model_path,map_location="cpu")
    m=MiniGPT(**ckpt["config"]); m.load_state_dict(ckpt["model_state_dict"]); m.eval()
    tok=Tokenizer.from_file(str(Path(model_path).parent/"tokenizer.json"))
    return m,tok

@torch.no_grad()
def generate(model,tok,user_text,max_new=200):
    prompt=f"<|user|>{user_text}<|end|><|assistant|>"
    ids=tok.encode(prompt).ids
    end_id=tok.token_to_id("<|end|>")
    x=torch.tensor([ids],dtype=torch.long)
    out=[]
    for _ in range(max_new):
        logits=model(x)
        nxt=logits[0,-1].argmax().item()
        if nxt==end_id: break
        out.append(nxt)
        x=torch.cat([x,torch.tensor([[nxt]])],dim=1)
    return tok.decode(out)
