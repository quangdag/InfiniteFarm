"""Khoi C2f cua YOLOv8 viet lai de torch-pruning cat duoc (C2f goc dung .chunk(2) ma thu vien khong theo duoi).

C2f_v2: cv1 (1 conv ra 2c kenh roi chia doi) -> cv0 + cv1 (2 conv, moi cai c kenh). Ket qua tinh giong het C2f.
Phai import duoc module nay khi nap lai model da cat (pickle luu ten lop 'c2f_v2.C2f_v2').
"""
import torch
import torch.nn as nn
from ultralytics.nn.modules.block import C2f
from ultralytics.nn.modules.conv import Conv


class C2f_v2(nn.Module):
    def __init__(self, c2f):
        super().__init__()
        c1, self.c = c2f.cv1.conv.in_channels, c2f.c
        self.cv0, self.cv1 = Conv(c1, self.c, 1, 1), Conv(c1, self.c, 1, 1)
        self.cv2, self.m = c2f.cv2, c2f.m
        sd = c2f.cv1.state_dict()
        for k, v in sd.items():
            if v.ndim:                                   # weight / bn weight, bias, running_mean/var: chia doi kenh ra
                self.cv0.state_dict()[k].copy_(v[:self.c])
                self.cv1.state_dict()[k].copy_(v[self.c:])
            else:                                        # num_batches_tracked
                self.cv0.state_dict()[k].copy_(v)
                self.cv1.state_dict()[k].copy_(v)
        for a in ("f", "i", "type", "np"):               # thuoc tinh dinh tuyen cua Ultralytics
            if hasattr(c2f, a):
                setattr(self, a, getattr(c2f, a))
        self.train(c2f.training)                         # Conv moi mac dinh o che do train -> BN dung thong ke lo

    def forward(self, x):
        y = [self.cv0(x), self.cv1(x)]
        y.extend(m(y[-1]) for m in self.m)
        return self.cv2(torch.cat(y, 1))


def thay_c2f(model):
    """Thay moi C2f trong model bang C2f_v2 (tai cho). Tra ve so khoi da thay."""
    n = 0
    for name, child in model.named_children():
        if isinstance(child, C2f):
            setattr(model, name, C2f_v2(child))
            n += 1
        else:
            n += thay_c2f(child)
    return n
