"""R8 quantitative foundation in the ATHENA interface; keep all five heads."""
import torch
from torch.nn import functional as F
from metis_v2 import CortexQuant, VERSION
from metis_neural import sha

class R8Brain(CortexQuant):
    def __init__(self,width=1344,depth=6,actions=26):
        super().__init__(width,depth,actions)
        self.width=width;self.depth=depth;self.actions=actions
    def config(self):return dict(self.cfg)
    def forward(self,x):
        if x.shape[-1]==96:x=F.pad(x,(0,64))
        if x.shape[-1]!=160:raise ValueError('METIS R8 input')
        return super().forward(x)

def load_r9_foundation(d):
    if d.get('version')!=VERSION or d.get('epoch',0)<1:raise ValueError('Fundação R8 inválida')
    m=R8Brain(**d['config']);m.load_state_dict(d['state']);m.eval()
    if m.parameters_count!=9307239:raise ValueError('R8 tamanho incompatível')
    # R6 caller expects the original training seed in the root.
    bundle=dict(d);bundle['seed']=int(d['settings']['seed']);bundle['epochs']=int(d['epoch']);return m,bundle
