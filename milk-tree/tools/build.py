"""Builds assets/raw.glb and src/data.json. Run: python3 tools/build.py  (needs `pip install bpy scipy`)"""
import bpy,sys,math,json,random,os
import numpy as np
from mathutils import Vector,Matrix
from scipy.ndimage import gaussian_filter1d
HERE=os.path.dirname(os.path.abspath(__file__));sys.path.insert(0,HERE)
from data import N,FAM,GRAFT
from info import INFO
random.seed(4);rng=np.random.default_rng(4)
bpy.ops.wm.read_factory_settings(use_empty=True)
import models as M  # creates materials on import, so it must follow the reset
sc=M.sc=bpy.context.scene
pos={k:np.array([v[0],v[2],v[1]],float) for k,v in N.items()}
par={k:v[5] for k,v in N.items()};kids={k:[c for c in N if par[c]==k] for k in N}
# shelves sit on the outer side of their node
shelf={}
for k,v in N.items():
    if not v[7]:continue
    o=pos[k][:2]*np.array([1,1.2]);o=o/(np.linalg.norm(o)+1e-9) if k!='milk' else np.array([0,-1.])
    big=k=='milk';r=1.2 if big else 1.0
    shelf[k]=(pos[k]+np.array([*o*(1.75 if big else r*.95),-.9 if big else .08]),r,math.atan2(o[0],-o[1]))
def anc(k):
    r=[k]
    while par[r[-1]]:r.append(par[r[-1]])
    return r[::-1]
strands=[(anc(k),N[k][6]) for k in N if not kids[k]]+[(anc(a)+[b],f) for a,b,f in GRAFT]
cnt={}
for p,_ in strands:
    for e in zip(p,p[1:]):cnt[e]=cnt.get(e,0)+1
tang={}
for k in N:
    inc=pos[k]-pos[par[k]] if par[k] else np.array([0,0,1.]);inc=inc/np.linalg.norm(inc);out=np.zeros(3)
    for c in kids[k]:d=pos[c]-pos[k];out+=d/np.linalg.norm(d)
    t=inc+.6*out+np.array([0,0,.5]);tang[k]=t/np.linalg.norm(t)
tang['root']=tang['milk']=np.array([0,0,1.])
ED={}
def edge(a,b):
    if(a,b) in ED:return ED[a,b]
    graft=par[b]!=a;r=np.random.default_rng(sum(map(ord,a))*131+sum(map(ord,b)))
    A,B=pos[a],pos[b];L=np.linalg.norm(B-A);n=max(16,int(L*9));t=np.linspace(0,1,n)[:,None]
    ta=tang[a]*L;tb=tang[b]*L
    if graft:d=B-A;tb=np.array([d[0]/L*.6,d[1]/L*.6,.7])*L
    c=(2*t**3-3*t**2+1)*A+(t**3-2*t**2+t)*ta+(-2*t**3+3*t**2)*B+(t**3-t**2)*tb
    w=np.sin(np.pi*t[:,0]);ph=r.random(3)*6.28;s=t[:,0]*L;amp=0 if b=='milk' else .09*min(L,6)
    for i,f in enumerate((1.15,1.25,1.35)):c[:,i]+=amp*w*np.sin(s*f+ph[i])
    if graft:c[:,2]+=.25*w*np.sin(s*2.1);c[:,1]+=.25*w*np.cos(s*2.1)
    # keep branches clear of every shelf they do not end at
    for _ in range(90):
        mv=np.zeros_like(c)
        for k,(q,rr,_a) in shelf.items():
            top=1.3 if k=='milk' else .55
            d=c-(q+np.array([0,0,top]));dist=np.linalg.norm(d,axis=1)+1e-6;need=(2.0 if k=='milk' else 1.55)+.1*math.sqrt(cnt[a,b])
            push=np.clip(need-dist,0,None)
            if k in(a,b):push=push*np.clip((np.minimum(s,L-s) if k==a and k==b else(s if k==a else L-s))/1.6-.5,0,1)
            mv+=d/dist[:,None]*push[:,None]
        m=mv*np.minimum(1,w*2.2)[:,None]*.3
        if np.abs(m).max()<.01:break
        c=c+gaussian_filter1d(m,5,axis=0,mode='constant')
        c[1:-1]=(c[1:-1]*2+c[:-2]+c[2:])/4
    ED[a,b]=c;return c
BARK={f:M.mat(FAM[f][0],.65,bump=.9,scale=3.5,col2=c2) for f,c2 in dict(cream='#6B4A1E',ferment='#1F4A46',cheese='#6A2A16',heat='#4E1E26',skim='#2C3F66').items()}
tubes={};leaves={};slot={}
def tube(X,R,ns):
    """Tube mesh with parallel-transported frames."""
    T=np.gradient(X,axis=0);T/=np.linalg.norm(T,axis=1)[:,None]
    u=np.cross(T[0],[.3,1,.1]);u/=np.linalg.norm(u);U=[]
    for t in T:u=u-t*(u@t);u/=np.linalg.norm(u);U.append(u)
    U=np.array(U);V=np.cross(T,U);a=np.arange(ns)/ns*2*np.pi
    return X[:,None]+R[:,None,None]*(np.cos(a)[None,:,None]*U[:,None]+np.sin(a)[None,:,None]*V[:,None])
for si,(p,f) in enumerate(strands):
    C=[];O=[];R=[];spans=[];s0=0;m0=0
    for e in zip(p,p[1:]):
        c=edge(*e);n=cnt[e];i=slot.get(e,0);slot[e]=i+1
        T=np.gradient(c,axis=0);T/=np.linalg.norm(T,axis=1)[:,None]
        U=np.cross(T,[.02,1,0.]);U/=np.linalg.norm(U,axis=1)[:,None];V=np.cross(T,U)
        seg=np.r_[0,np.cumsum(np.linalg.norm(np.diff(c,axis=0),axis=1))]
        r=.12+.013*math.sqrt(n)+(.035 if n==1 else 0);rad=0 if n==1 else r*1.38*math.sqrt(i+.5)
        ang=i*2.39996+(s0+seg)*(1.15 if n<8 else .62);s0+=seg[-1]
        off=(np.cos(ang)[:,None]*U+np.sin(ang)[:,None]*V)*rad;rr=np.full(len(c),r)
        if e[1]==p[-1]:rr*=np.linspace(1,.6,len(c))
        C.append(c[:-1]);O.append(off[:-1]);R.append(rr[:-1]);spans.append((e,m0,m0+len(c)-1));m0+=len(c)-1
    C=np.vstack(C);O=gaussian_filter1d(np.vstack(O),4.5,axis=0,mode='nearest');R=gaussian_filter1d(np.concatenate(R),6,mode='nearest');X=C+O
    # root flare
    a=si*2.39996;Lr=2.6+2.2*((si*.618)%1);k=22;q=np.linspace(1,0,k)[:,None]
    g=X[0]+np.array([math.cos(a),math.sin(a),0])*Lr*q**1.3+np.array([0,0,1])*(-.75*q**.6+.35*np.exp(-((q-.45)/.2)**2)*(si%3==0))
    g[:,0]+=.2*np.sin(q[:,0]*7+si)*q[:,0]
    X=np.vstack([g[:-1],X]);X=gaussian_filter1d(X,2,axis=0,mode='nearest');R=np.r_[np.linspace(.05,R[0],k-1),R]
    V=tube(X,R,9);e0,_,b0=spans[0];spans=[(e,(0 if i==0 else a_+k-1),b_+k-1) for i,(e,a_,b_) in enumerate(spans)]
    for e,i0,i1 in spans:
        i1=min(i1,len(X)-1);tubes.setdefault((e,f),[]).append(V[i0:i1+1])
        if cnt[e]<=2:
            c=X[i0:i1+1];LL=leaves.setdefault(e,[[],[]]);T=np.gradient(c,axis=0);T/=np.linalg.norm(T,axis=1)[:,None]
            for _ in range(int(len(c)*1.5)):
                j=rng.integers(len(c)//7,len(c));t=T[j];d=rng.normal(size=3);d-=d@t*t;d/=np.linalg.norm(d)
                ax=d+.6*t+np.array([0,0,.15]);ax/=np.linalg.norm(ax);sd=np.cross(ax,rng.normal(size=3));sd/=np.linalg.norm(sd);nn=np.cross(ax,sd)
                s=.3+.28*rng.random();b=c[j]+d*.1;o=len(LL[0])
                for u,w,h in((0,0,0),(.18,.13,.03),(.45,.22,.05),(.75,.14,.02),(1,0,-.12),(.75,-.14,.02),(.45,-.22,.05),(.18,-.13,.03),(.45,0,-.02)):
                    LL[0].append(b+ax*(.06+s*u)+sd*s*w*1.2+nn*s*h)
                LL[1]+=[(o+8,o+q_,o+(q_+1)%8) for q_ in range(8)]
for (e,f),parts in tubes.items():
    v=[];fc=[]
    for V in parts:
        o=len(v);m,ns=V.shape[:2];v+=list(V.reshape(-1,3))
        fc+=[(o+i*ns+j,o+i*ns+(j+1)%ns,o+(i+1)*ns+(j+1)%ns,o+(i+1)*ns+j) for i in range(m-1) for j in range(ns)]
        fc.append(tuple(o+(m-1)*ns+j for j in range(ns)))
    M.mesh(v,fc,BARK[f]).name='e|%s|%s|%s'%(*e,f)
leafm=M.mat('#6F9F42',.55);leafm.name='leaf'
for e,(v,fc) in leaves.items():M.mesh(v,fc,leafm).name='l|%s|%s'%e
# products
wood=M.mat('#B98A57',.6,bump=.2,scale=3,col2='#9A6C3F');bk=M.mat('#4A3222',.8,bump=.8,scale=6);out=[]
for k,vv in N.items():
    if k not in shelf:continue
    c,r,ang=shelf[k];before=set(sc.objects);q=M.P(*c,1.2)
    q.lathe([(0,0),(r/1.2*.96,0),(r/1.2,-.02)],wood);q.lathe([(r/1.2,-.02),(r/1.2*1.02,-.1),(r/1.2*.95,-.2),(0,-.22)],bk)
    sh=set(sc.objects);M.model(vv[7],q);new=set(sc.objects)-before
    bpy.context.view_layer.update();cv=Vector(c)
    RZ=Matrix.Translation(cv)@Matrix.Rotation(ang*.6,4,'Z')@Matrix.Translation(-cv)
    for o in new:o.matrix_world=RZ@o.matrix_world
    bpy.ops.object.select_all(action='DESELECT')
    for o in new:o.select_set(True)
    bpy.context.view_layer.objects.active=next(o for o in new if o.type=='MESH')
    bpy.ops.object.convert(target='MESH');bpy.ops.object.join();bpy.ops.object.transform_apply(location=True,rotation=True,scale=True)
    bpy.context.object.name='p|'+k
def real(k):
    while k and not N[k][7]:k=par[k]
    return k if k!='root' else None
for k,vv in N.items():
    if k not in shelf:continue
    c,r,_=shelf[k];ps=[p for p in[real(par[k])]+[a for a,b,_f in GRAFT if b==k] if p]
    ch=[x for x in N if x in shelf and (real(par[x])==k or any(a==k and b==x for a,b,_f in GRAFT))]
    out.append(dict(id=k,name=vv[3].capitalize() if k=='milk' else vv[3],sub=vv[4],info=INFO[k],fam=vv[6],parents=ps,children=ch,at=[round(float(z),3) for z in(c[0],c[2],-c[1])]))
E_=[[a,b] for a,b in cnt]
json.dump(dict(products=out,edges=E_,families={k:dict(color=v[0],name=v[1]) for k,v in FAM.items()}),open(HERE+'/../src/data.json','w'),ensure_ascii=False,indent=1)
bpy.ops.export_scene.gltf(filepath=HERE+'/../assets/raw.glb',export_format='GLB',export_apply=True,export_extras=True,export_texcoords=False,export_animations=False)
