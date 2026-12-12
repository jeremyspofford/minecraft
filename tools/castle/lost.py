"""Reader for .mcstructure files and scans -> which designed blocks are missing (used by repair_piece.py)."""
import sys,struct,re,json,subprocess,collections
def nbt(b):
    i=[0]
    def rd(f): s=struct.calcsize(f); v=struct.unpack_from(f,b,i[0])[0]; i[0]+=s; return v
    def s(): n=rd('<H'); v=b[i[0]:i[0]+n].decode(); i[0]+=n; return v
    def pl(t):
        if t==1: return bool(rd('<b'))
        if t==2: return rd('<h')
        if t==3: return rd('<i')
        if t==4: return rd('<q')
        if t==5: return rd('<f')
        if t==8: return s()
        if t==9:
            k=rd('<b'); n=rd('<i')
            if k==3: v=list(struct.unpack_from(f'<{n}i',b,i[0])); i[0]+=4*n; return v
            return [pl(k) for _ in range(n)]
        if t==10:
            d={}
            while True:
                k=rd('<b')
                if k==0: return d
                n=s(); d[n]=pl(k)
    t=rd('<b'); s(); return pl(t)
def load(f):
    d=nbt(open(f,'rb').read()); sx,sy,sz=d['size']; p=[q['name'][10:] for q in d['structure']['palette']['default']['block_palette']]; c=d['structure']['block_indices'][0]
    return (sx,sy,sz),lambda x,y,z:(None if c[(x*sy+y)*sz+z]<0 else p[c[(x*sy+y)*sz+z]])
def load_full(f):
    d=nbt(open(f,'rb').read()); sx,sy,sz=d['size']; s=d['structure']['palette']['default']['block_palette']; c=d['structure']['block_indices'][0]
    import mcstruct
    def st(q): return q['name'],q['states']
    p=[st(q) for q in s]; return (sx,sy,sz),lambda x,y,z:(None if c[(x*sy+y)*sz+z]<0 else p[c[(x*sy+y)*sz+z]])
def scan(x1,y1,z1,x2,y2,z2,where='lab'):
    cmd=['bash','tools/frostfire/lab.sh','scan'] if where=='lab' else ['bash','tools/live_scan.sh']
    out=subprocess.run(cmd+[str(v) for v in (x1,y1,z1,x2,y2,z2)],capture_output=True,text=True).stdout; g={}; leg={}
    L=[]
    for l in out.split('\n'):
        m=re.match(r".*?y=(-?\d+) x1=(-?\d+) z1=(-?\d+) (.*)$",l)
        if m: L.append((int(m[1]),int(m[2]),int(m[3]),m[4].split('|')))
        elif 'legend ' in l: leg=json.loads(l.split('legend ',1)[1])
    for y,a,b,rows in L:
        for j,r in enumerate(rows):
            for i,ch in enumerate(r): g[(a+i,y,b+j)]='air' if ch=='.' else leg.get(ch,'?').replace('minecraft:','')
    return g
def losses(f,ox,oy,oz,box,where='lab'):
    (sx,sy,sz),get=load(f); g=scan(*box,where=where); out=[]
    for (x,y,z),n in g.items():
        a,b,c=x-ox,y-oy,z-oz
        if 0<=a<sx and 0<=b<sy and 0<=c<sz:
            w=get(a,b,c)
            if w and w!=n: out.append((x,y,z,w,n))
    return out,g
