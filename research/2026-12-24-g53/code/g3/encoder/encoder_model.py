import torch
from torch import nn
class ComponentCausalEncoder(nn.Module):
    """Shared unidirectional GRU over 120 Hz states; emits 4 component crowns at every tick.
    Expected x: [N,T,C,F]; each (sample,corner) is an independent length-T sequence."""
    def __init__(self,fin=12,hidden=96,layers=2,components=4):
        super().__init__(); self.hidden=hidden; self.layers=layers; self.components=components
        self.gru=nn.GRU(fin,hidden,num_layers=layers,batch_first=True,dropout=0.0)
        self.head=nn.Linear(hidden,1)
    def forward(self,x):
        N,T,C,F=x.shape
        z=x.permute(0,2,1,3).reshape(N*C,T,F)       # temporal order preserved
        h,_=self.gru(z)                              # causal: only past->present
        y=self.head(h).reshape(N,C,T).permute(0,2,1) # [N,T,C]
        return y
