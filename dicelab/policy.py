"""Shared, non-privileged actor and value model. Actions 1..60 encode bids, 0 calls."""
import numpy as np
import torch
from torch import nn

A = torch.arange(1, 61)
Q = (A - 1) // 6 + 1
F = (A - 1) % 6
HISTORIES = ('last','two','full')
MODES = ('cancel','always','none')

def features(counts, bids, seats, mode='cancel', history='full', min_bid=3):
    """counts[B,6], bids[B,60] binary, seats[B]. Strict order is recoverable."""
    dev = counts.device
    a = A.to(dev)
    q, f = Q.to(dev), F.to(dev)
    bids = bids.float()
    counts = counts.float()
    last = (bids * a).amax(1).long()
    wild = (bids[:,::6].sum(1) == 0) if mode=='cancel' else torch.full_like(last, mode=='always', dtype=torch.bool)
    support = counts + (counts[:,0] * wild)[:,None]
    support[:,0] = counts[:,0]
    need = q - support.long()[:,f]
    prev = last[:,None] == a
    if history == 'full':
        visible = bids
    elif history == 'last':
        visible = prev.float()
    elif history == 'two':
        second = (bids * ~prev * a).amax(1)
        visible = prev | (a == second[:,None])
    else:
        raise ValueError(history)
    required = (need * prev).sum(1)
    x = torch.cat([counts/3, seats.float()[:,None], wild.float()[:,None],
        (last.float()/60)[:,None], (required.float()/5)[:,None], prev.float(), visible.float()],1)
    legal = torch.cat([(last>0)[:,None], (a>last[:,None]) & (q>=min_bid)],1)
    return x, need + 5, legal

class Policy(nn.Module):
    def __init__(self, history='full', mode='cancel', hidden=128, min_bid=3):
        super().__init__()
        assert mode in MODES and history in HISTORIES and 1<=min_bid<=10
        self.config = dict(history=history, mode=mode, hidden=hidden, min_bid=min_bid)
        self.body = nn.Sequential(nn.Linear(130,hidden),nn.Tanh(),nn.Linear(hidden,hidden),nn.Tanh())
        self.head = nn.Linear(hidden,62)
        self.offset = nn.Parameter(torch.zeros(16))
        with torch.no_grad():
            self.head.weight[:61] *= 0.1
            self.head.bias.zero_()
    def encode(self, counts, bids, seats):
        return features(counts,bids,seats,self.config['mode'],self.config['history'],self.config['min_bid'])
    def forward(self,x,need,legal):
        y = self.head(self.body(x))
        logits = torch.cat((y[:,:1],y[:,1:61]+self.offset[need]),1)
        return logits.masked_fill(~legal,-1e9), y[:,61].tanh()

def load_policy(path, device='cpu'):
    data = torch.load(path, map_location='cpu', weights_only=True)
    m = Policy(**data['config'])
    m.load_state_dict(data['model'])
    return m.to(device).eval()

@torch.no_grad()
def infer_numpy(model, counts, histories, seats):
    """Batch inference for public histories using face-count vectors."""
    n = len(histories)
    bids = np.zeros((n,60),dtype=np.float32)
    for i,h in enumerate(histories):
        if len(h):
            bids[i,np.asarray(h,dtype=int)-1]=1
    dev = next(model.parameters()).device
    args = [torch.as_tensor(x,device=dev) for x in (counts,bids,seats)]
    logits,v = model(*model.encode(*args))
    return logits.softmax(1).cpu().numpy(), v.cpu().numpy()
