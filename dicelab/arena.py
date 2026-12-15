"""Vectorized, single-hand 2x5 dice rollouts. No hand or hidden label reaches the other player."""
import math
import torch
from .policy import Policy, features, A, Q, F

def tail(p,k):
    return sum(math.comb(5,j)*p**j*(1-p)**(5-j) for j in range(max(0,k),6))

TAIL = torch.tensor([[tail(p,i) for i in range(-5,11)] for p in (1/6,1/3)],dtype=torch.float32)
THRESHOLD = {'prob':0.5,'skeptic':0.69,'trust':0.23}

def deal(n,dev='cpu',gen=None):
    dice=torch.randint(6,(n,2,5),generator=gen,device=dev)
    return torch.zeros((n,2,6),device=dev).scatter_add_(2,dice,torch.ones_like(dice,dtype=torch.float32))

def rule(strategy,x,need,legal):
    if strategy=='random':
        return legal.float()/legal.sum(1,keepdim=True)
    if strategy=='blind':
        # Memoryless, hand-independent null. Always take the smallest raise or challenge.
        p=legal.float()
        p[:,1:] *= (p[:,1:].cumsum(1)==1)
        p[:,0] *= 0.55
        return p/p.sum(1,keepdim=True)
    wild=(x[:,7:8].bool() & (F.to(x.device)!=0))
    ps=TAIL.to(x.device)[wild.long(),need]
    last=(ps*x[:,10:70]).sum(1)
    best=ps.masked_fill(~legal[:,1:],-1).argmax(1)+1
    call=legal[:,0] & ((last<THRESHOLD[strategy]) | ~legal[:,1:].any(1))
    return torch.zeros_like(legal,dtype=torch.float32).scatter_(1,torch.where(call,0,best)[:,None],1.)

@torch.no_grad()
def rollout(player, rival, hands, seats, mode='cancel', min_bid=3, collect=False, uniforms=None):
    """seats[i] is player's seat, rival takes other. None: both players are the learner.
    Each row of collected decisions receives the terminal outcome for its acting seat."""
    n=len(hands)
    dev=hands.device
    ids=torch.arange(n,device=dev)
    hist=torch.zeros(n,60,device=dev)
    result=torch.empty(n,device=dev)
    ends=torch.empty(n,device=dev,dtype=torch.long)
    trail=[]
    selfplay = rival is None
    for turn in range((11-min_bid)*6+1):
        s=turn%2
        own=hands[ids,s]
        actseat=torch.full_like(ids,s)
        learn=(seats[ids]==s) if not selfplay else torch.ones_like(ids,dtype=torch.bool)
        if isinstance(player,Policy):
            x,need,legal=player.encode(own,hist,actseat)
            logits,val=player(x,need,legal)
            p=logits.softmax(1)
        else:
            x,need,legal=features(own,hist,actseat,mode,'full',min_bid)
            p=rule(player,x,need,legal)
        if not selfplay:
            if isinstance(rival,Policy):
                if isinstance(player,Policy) and player.config==rival.config:
                    rp=rival(x,need,legal)[0].softmax(1)
                else:
                    rp=rival(*rival.encode(own,hist,actseat))[0].softmax(1)
            else:
                rp=rule(rival,x,need,legal)
            p=torch.where(learn[:,None],p,rp)
        # Inverse CDF, with the actual row sum as denominator to guard roundoff.
        u=uniforms[turn,ids] if uniforms is not None else torch.rand(len(ids),device=dev)
        cdf=p.cumsum(1)
        acts=(cdf <= (u*cdf[:,-1])[:,None]).sum(1).clamp_max(60)
        if collect:
            ll=p.gather(1,acts[:,None]).squeeze(1).clamp_min(1e-30).log()
            trail.append([t[learn] for t in (x,need,legal,acts,ll,val,ids,actseat)])
        call=acts==0
        done=ids[call]
        prev=x[call,10:70].argmax(1)
        face=prev%6
        count=hands[done].sum(1)
        true=count.gather(1,face[:,None]).flatten() + count[:,0]*x[call,7]*(face!=0) >= prev//6+1
        winners=torch.where(true,1-s,s)
        result[done]=torch.where(winners==seats[done],1.,-1.)
        ends[done]=turn+1
        keep=~call
        ids=ids[keep]
        if not len(ids):
            break
        hist=hist[keep]
        hist.scatter_(1,(acts[keep]-1)[:,None],1.)
    if len(ids):
        raise RuntimeError('non-terminating hand')
    if collect:
        x,need,legal,acts,ll,val,index,seat=[torch.cat(z) for z in zip(*trail)]
        rewards=torch.where(seats[index]==seat,result[index],-result[index])
        return result,ends,(x,need,legal,acts,ll,val,rewards)
    return result,ends

def paired(player,rival,n,seed,mode='cancel',min_bid=3,device='cpu'):
    # Identical ordered deals replayed with policies swapping seats.
    gen=torch.Generator(device=device).manual_seed(seed)
    hands=deal(n,device,gen)
    u=torch.rand(2,(11-min_bid)*6+1,n,generator=gen,device=device)
    out=[]
    for seat in range(2):
        out.append(rollout(player,rival,hands,torch.full((n,),seat,device=device,dtype=torch.long),
                        mode,min_bid,uniforms=u[seat]))
    return [torch.stack(a,1).cpu().numpy() for a in zip(*out)]
