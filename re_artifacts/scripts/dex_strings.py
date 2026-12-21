#!/usr/bin/env python3
import sys, json
from pathlib import Path
# minimal DEX string reader (no androguard)
def uleb(data, off):
    r=0; s=0
    while True:
        b=data[off]; off+=1
        r |= (b&0x7f)<<s
        if b < 0x80: return r, off
        s+=7
def mutf8(data):
    out=[]; i=0; n=len(data)
    while i<n:
        b=data[i]; i+=1
        if b==0: break
        if b<0x80: out.append(chr(b))
        elif (b&0xe0)==0xc0 and i<n:
            b2=data[i]; i+=1; out.append(chr(((b&0x1f)<<6)|(b2&0x3f)))
        elif (b&0xf0)==0xe0 and i+1<n:
            b2=data[i]; b3=data[i+1]; i+=2; cp=((b&0x0f)<<12)|((b2&0x3f)<<6)|(b3&0x3f); out.append(chr(cp))
        else:
            # surrogate pair / 4-byte encoded as two 3-byte in MUTF-8
            if (b&0xf0)==0xe0 and i+1<n:
                pass
            out.append('?')
    return ''.join(out)
def read_strings(path):
    d=Path(path).read_bytes()
    # header
    string_ids_size = int.from_bytes(d[56:60],'little')
    string_ids_off  = int.from_bytes(d[60:64],'little')
    out=[]
    for i in range(string_ids_size):
        off = int.from_bytes(d[string_ids_off+i*4:string_ids_off+i*4+4],'little')
        strlen, p = uleb(d, off)
        # read mutf8 bytes until null
        end=d.find(b'\x00', p)
        s=d[p:end].decode('utf-8','replace')
        out.append(s)
    return out

if __name__=='__main__':
    for p in sys.argv[1:]:
        for s in read_strings(p):
            print(s)
