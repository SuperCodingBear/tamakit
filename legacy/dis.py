# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
import re,sys
SRC=__import__('os').path.join(__import__('os').path.dirname(__import__('os').path.dirname(__import__('os').path.abspath(__file__))), 'emu', 'cpu.c')
M={'MASK_4B':0xF00,'MASK_6B':0xFC0,'MASK_7B':0xFE0,'MASK_8B':0xFF0,'MASK_10B':0xFFC,'MASK_12B':0xFFF}
ops=[]
for line in open(SRC):
    m=re.search(r'\{"(.*?)"\s*,\s*(0x[0-9A-F]+)\s*,\s*(\w+)\s*,\s*(\d+)\s*,\s*(\w+)',line)
    if m:
        fmt,code,mask,s1,m2=m.groups()
        mask=int(mask,16) if mask.startswith('0x') else M[mask]
        ops.append((fmt.strip(),int(code,16),mask,int(s1),int(m2,16) if m2.startswith('0x') else int(m2)))
def dis(word):
    for fmt,code,mask,shift,m2 in ops:
        if word&mask==code:
            if shift:
                a1=(word&m2)>>shift; a2=word&~mask&~m2&0xFFF
            else:
                a1=word&~mask&0xFFF; a2=0
            n=fmt.count('%')
            try: return fmt%((a1,a2)[:n]) if n else fmt
            except Exception: return fmt
    return '???'
RN={0:'A',1:'B',2:'MX',3:'MY'}
def load(p):
    d=open(p,'rb').read(); return [(d[i]<<8)|d[i+1] for i in range(0,len(d),2)]
if __name__=='__main__':
    w=load(sys.argv[1]); a=int(sys.argv[2],16); n=int(sys.argv[3],0)
    for i in range(a,a+n): print(f"{i:04X}  {w[i]:03X}  {dis(w[i])}")
