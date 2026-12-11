import json,re,sys
log,binf,x1,x2,z=sys.argv[1],sys.argv[2],int(sys.argv[3]),int(sys.argv[4]),int(sys.argv[5]); raw=open(binf,"rb").read()
E=lambda x,zz:(raw[(x+288)*448+(zz+224)]+128)%256-128
t=re.sub(r"\x1b\[[0-9;?]*[a-zA-Z]","",open(log,errors="replace").read()).replace("\r","")
layers={};lg=None;last=None
for line in t.split("\n"):
    if "[CLAUDE-SCAN] " not in line: continue
    b=line.split("[CLAUDE-SCAN] ",1)[1].rstrip()
    m=re.match(r"y=(-?\d+) x1=(-?\d+) z1=(-?\d+) (.*)$",b)
    if m: layers[int(m[1])]=m[4]
    elif b.startswith("legend "): lg=json.loads(b[7:])
    elif b.startswith("done"): last=(layers,lg); layers={};lg=None
L,G=last; nm=lambda c:"air" if c=="." else G.get(c,"?").replace("minecraft:","")
ok=0; bad=[]; water=0; types={}
for i,x in enumerate(range(x1,x2+1)):
    solid=[y for y in sorted(L) if nm(L[y][i]) not in ("air","water")]
    top=max(solid); exp=63+E(x,z); types[nm(L[top][i])]=types.get(nm(L[top][i]),0)+1
    if any(nm(L[y][i])=="water" for y in L): water+=1
    if top==exp: ok+=1
    else: bad.append((x,top,exp))
print(f"  z={z} x{x1}..{x2}: {ok}/{x2-x1+1} columns match | water columns {water} | mismatches {bad[:3]} | surfaces {dict(sorted(types.items(),key=lambda kv:-kv[1])[:5])}")
