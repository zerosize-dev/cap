# shared helpers for the floor ladder generators
import sys; from rg import *
H=s64(0x8080808080808080); M7=0x7f7f7f7f7f7f7f7f; ONES=0x0101010101010101
TOP=s64(0xff00000000000000)
G=0x0002040810204081      # lane-hibit -> top-byte gather multiplier
DB=0x03f79d71b4cb0a89     # de Bruijn 64
def rep(b): return int.from_bytes(bytes([b])*8,'little')
def dbtab():
    t=[0]*64
    for p in range(64):
        t[(((1<<p)*DB)&((1<<64)-1))>>58]=p
    return (bytes(t)+bytes(8)).hex()
def gather(f,r,acc,k):
    """r: lanes with hibit flags (clean).  returns acc with byte k = 8 flags (k=0 first word). chain form acc=(acc>>8)|(p&TOP)"""
    p=f.mul(r,G)
    t=f.and_(p,TOP)
    if acc is None: return t
    return f.or_(f.shr(acc,8),t)
def popcnt(f,x):
    x=f.sub(x,f.and_(f.shr(x,1),0x5555555555555555))
    x=f.add(f.and_(x,0x3333333333333333),f.and_(f.shr(x,2),0x3333333333333333))
    x=f.and_(f.add(x,f.shr(x,4)),0x0f0f0f0f0f0f0f0f)
    return f.shr(f.mul(x,ONES),56)
TZ=__import__('os').environ.get('TZ64','u8')
def tzstep(f,m):
    """returns (pos, m_next): lowest set bit position via de Bruijn + table"""
    iso=f.and_(m,f.neg(m))
    idx=f.shr(f.mul(iso,DB),58)
    if TZ=='i64':
        pos=f.and_(f.cdl(0,idx,"i64x1"),63)       # unaligned i64 load from byte table (8B padded), mask
    else:
        pos=f.emit("Cast","i64x1",f.cdl(0,idx,"u8x1"),0)
    return pos, f.xor(m,iso)

TAGS={'"':1,'{':2,'[':3,'}':4,']':5,'S':6}
def tagtab_hex():
    out=b''
    for b in range(256):
        c=chr(b)
        t=TAGS['S']
        if c in TAGS: t=TAGS[c]
        out+=(t<<60).to_bytes(8,'little')
    return out.hex()
def cls_hex():
    # 0 scalar, 1 quote, 2 struct
    t=bytearray(256)
    t[0x22]=1
    for c in b'{[}]': t[c]=2
    return bytes(t).hex()
