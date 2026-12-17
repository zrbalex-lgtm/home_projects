"""Procedural product models (Blender). Every model stands on z=0 and faces -y."""
import bpy, math, random
import numpy as np
sc=None
rng=np.random.default_rng(4)
MC={}
def lin(h):
    c=[int(h[i:i+2],16)/255 for i in(1,3,5)]
    return tuple(x/12.92 if x<.04045 else((x+.055)/1.055)**2.4 for x in c)
def mat(col,rough=.45,metal=0,sss=0,noise=0,scale=8,bump=0,emit=0,col2=None,coat=0):
    """Plain PBR material; noise parameters travel to the web shader as custom props."""
    k=(str(col),rough,metal,scale,bump,col2,coat)
    if k in MC:return MC[k]
    m=bpy.data.materials.new('m%d'%len(MC));m.use_nodes=True
    b=next(n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
    b.inputs['Base Color'].default_value=(*lin(col),1)
    b.inputs['Roughness'].default_value=rough;b.inputs['Metallic'].default_value=metal
    if col2 or bump:
        m['nscale']=float(scale);m['nbump']=float(bump);m['col2']=col2 or col
    MC[k]=m;return m
def glass():
    if 'g' not in MC:
        m=mat('#EAF6F8',.05);m.name='glass';MC['g']=m
    return MC['g']
def mesh(v,f,m,loc=(0,0,0),smooth=True,bevel=0,rot=(0,0,0),scale=1):
    me=bpy.data.meshes.new('o');me.from_pydata([tuple(map(float,p)) for p in v],[],f);me.update()
    ob=bpy.data.objects.new('o',me);sc.collection.objects.link(ob)
    me.materials.append(m);ob.location=loc;ob.rotation_euler=rot;ob.scale=(scale,)*3 if np.isscalar(scale) else scale
    if smooth:
        for p in me.polygons:p.use_smooth=True
    if bevel:
        b=ob.modifiers.new('b','BEVEL');b.width=bevel;b.segments=3;b.limit_method='ANGLE'
    return ob
class P:
    """Local frame for one product; base at z=0."""
    def __init__(s,x,y,z,k):s.o=(x,y,z);s.k=k
    def at(s,p):return tuple(s.o[i]+p[i]*s.k for i in range(3))
    def lathe(s,prof,m,p=(0,0,0),n=36,rot=(0,0,0),sc_=(1,1,1),a0=0,a1=2*math.pi):
        full=abs(a1-a0-2*math.pi)<1e-6;c=n if full else n+1
        v=[(r*math.cos(a0+(a1-a0)*j/n),r*math.sin(a0+(a1-a0)*j/n),z) for r,z in prof for j in range(c)]
        f=[(i*c+j,i*c+(j+1)%c,(i+1)*c+(j+1)%c,(i+1)*c+j) for i in range(len(prof)-1) for j in range(n)]
        return mesh(v,f,m,s.at(p),rot=rot,scale=tuple(s.k*q for q in sc_))
    def box(s,d,m,p=(0,0,0),rot=(0,0,0),bevel=.04):
        a,b,c=d[0]/2,d[1]/2,d[2]
        v=[(x,y,z) for z in(0,c) for x,y in((-a,-b),(a,-b),(a,b),(-a,b))]
        f=[(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]
        return mesh(v,f,m,s.at(p),False,bevel,rot,s.k)
    def prism(s,pts,h,m,p=(0,0,0),rot=(0,0,0),bevel=.03):
        n=len(pts);v=[(*q,0) for q in pts]+[(*q,h) for q in pts]
        f=[tuple(range(n))[::-1],tuple(range(n,2*n))]+[(i,(i+1)%n,n+(i+1)%n,n+i) for i in range(n)]
        return mesh(v,f,m,s.at(p),False,bevel,rot,s.k)
    def ball(s,r,m,p,sq=1,lump=0):
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3 if r>.2 else 2,radius=r*s.k,location=s.at(p))
        o=bpy.context.object;o.scale=(1,1,sq);o.data.materials.append(m)
        o.rotation_euler=(random.random()*lump*3,random.random()*lump*3,random.random()*6)
        if lump:
            for v in o.data.vertices:v.co*=1+rng.normal()*.015*lump+lump*.12*math.sin(v.co.x*9/r/4+v.co.z*7+v.co.y*5)
        for q in o.data.polygons:q.use_smooth=True
        return o
WHITE='#FBF7EC';CERAM=mat('#3E6C86',.25,coat=.5);TERRA=mat('#B4623C',.5,bump=.1)
def milkm(c=WHITE):return mat(c,.28,coat=.3)
def glassof(q,c,h=1.25,r=.42,foam=None,straight=False):
    b=r*(1 if straight else .78)
    q.lathe([(0,.06),(b-.03,.06),(r-.05,h*.86),(0,h*.86)],milkm(c))
    q.lathe([(0,0),(b,0),(b+.01,.04),(r,h),(r-.03,h),(b-.02,.05)],glass())
    if foam:
        for i in range(16):
            a=random.random()*6.3;d=random.random()*(r-.12);q.ball(.06+.05*random.random(),milkm(foam),(d*math.cos(a),d*math.sin(a),h*.87),.6)
def jar(q,c,lid='#C8A24A',cloth=None,h=1.1,r=.5):
    q.lathe([(0,.04),(r-.05,.04),(r-.04,h*.74),(0,h*.76)],milkm(c))
    q.lathe([(0,0),(r-.04,0),(r,.06),(r,h*.72),(r-.1,h*.86),(r-.1,h)],glass())
    if cloth:
        q.lathe([(0,h+.06),(r-.12,h+.05),(r-.06,h),(r-.07,h-.1),(r+.06,h-.26)],mat(cloth,.9,bump=.3,scale=30))
        q.lathe([(r-.05,h-.07),(r-.02,h-.1),(r-.05,h-.13)],mat('#8A5A2B',.8))
    else:q.lathe([(0,h+.1),(r-.1,h+.1),(r-.06,h+.07),(r-.06,h-.06)],mat(lid,.3,.9))
def bowl(q,m,r=.68,h=.5):
    q.lathe([(0,.03),(.28,0),(.3,.06),(r*.8,h*.45),(r,h),(r-.05,h),(r*.75,h*.5),(0,h*.4)],m)
def mound(q,c,r=.6,z=.36,h=.42,swirl=True,rough=.35):
    n=64;pr=14;v=[];
    for i in range(pr+1):
        t=i/pr
        for j in range(n):
            a=j/n*2*math.pi;rr=r*(1-t)
            w=(.05*math.sin(3*a+t*9)*(t*(1-t)*4)) if swirl else 0
            v.append((rr*math.cos(a),rr*math.sin(a),z+h*(1-(1-t)**2.2)+w))
    f=[(i*n+j,i*n+(j+1)%n,(i+1)*n+(j+1)%n,(i+1)*n+j) for i in range(pr) for j in range(n)]
    mesh(v,f,mat(c,rough,coat=.3),q.at((0,0,0)),scale=q.k)
def lumps(q,c,n,rad,size,z=.4,h=.35,lump=1,rough=.6):
    for i in range(n):
        a=random.random()*6.3;d=rad*math.sqrt(random.random())
        q.ball(size*(.7+.6*random.random()),mat(c,rough,bump=.25,scale=14),(d*math.cos(a),d*math.sin(a),z+h*(1-(d/rad)**2)*random.random()**.4),.85,lump)
def swirl(q,c,r=.42,z=.1,turns=4,h=.95):
    cu=bpy.data.curves.new('c','CURVE');cu.dimensions='3D';cu.bevel_depth=.15*q.k;cu.bevel_resolution=3
    sp=cu.splines.new('POLY');n=160;sp.points.add(n-1)
    for i in range(n):
        t=i/(n-1);a=t*turns*2*math.pi;rr=r*(1-t)**.8
        sp.points[i].co=(*q.at((rr*math.cos(a),rr*math.sin(a),z+h*t)),1);sp.points[i].radius=1.1*(1-t)**.5+.08
    o=bpy.data.objects.new('s',cu);sc.collection.objects.link(o);cu.materials.append(milkm(c))
def wheel(q,rind,paste,r=.72,h=.42,holes=0,veins=False,cut=1.0,rot=-1.95):
    # wheel with a wedge removed towards the camera and the wedge lying in front
    a0=rot+cut/2;a1=rot-cut/2+2*math.pi;n=60
    pts=[(0,0)]+[(r*math.cos(a0+(a1-a0)*i/n),r*math.sin(a0+(a1-a0)*i/n)) for i in range(n+1)]
    pm=mat(paste,.5,col2='#4F7F93' if veins else None,scale=7 if veins else 8,bump=.12)
    q.prism(pts,h,pm,(0,.12,0),bevel=.02)
    q.lathe([(r+.012,.0),(r+.035,.04),(r+.035,h-.04),(r+.01,h+.018),(0.02,h+.018)],mat(rind,.5,bump=.2,scale=6),(0,.12,0),a0=a0,a1=a1)
    w=cut*.8;pp=[(0,0)]+[(r*.95*math.cos(-w/2+w*i/12),r*.95*math.sin(-w/2+w*i/12)) for i in range(13)]
    q.prism(pp,h*.95,pm,(-.1,-.62,0),rot=(0,0,.12),bevel=.02)
    if holes:
        for i in range(holes):
            x=.15+.4*random.random();q.ball(.03+.025*random.random(),mat('#A8700F',.8),(-.1+x,-.62-x*math.tan(w/2)*.93+.05*x,.08+.25*random.random()))
def model(t,q):
    if t=='milk':
        pr=[(0,.05),(.5,.05),(.55,.15),(.55,1.0),(.5,1.2),(.28,1.5),(.25,1.62),(0,1.62)]
        q.lathe(pr,milkm());q.lathe([(0,0),(.55,0),(.6,.1),(.6,1.02),(.55,1.25),(.31,1.55),(.28,1.85),(.33,1.9),(.33,1.96),(.27,1.96)],glass())
        q.lathe([(0,2.03),(.3,2.03),(.36,1.98),(.36,1.86)],mat('#3F78B5',.3,.8))
    elif t in('can','dulce'):
        q.lathe([(0,0),(.47,0),(.5,.03),(.5,.1),(.47,.12),(.47,.85),(.5,.88),(.5,.95),(.46,.95),(.45,.88),(0,.88)],mat('#D9DDE0',.25,1))
        q.lathe([(.475,.16),(.475,.81)],mat('#2F6FB0' if t=='can' else '#8A3B20',.4))
        q.lathe([(.48,.36),(.48,.61)],mat('#FFFFFF',.4))
        q.ball(.28,milkm('#FFF3D2' if t=='can' else '#A85A1C'),(0,0,.9),.45)
        q.lathe([(.0,.9),(.43,.895)],milkm('#FFF0CC' if t=='can' else '#9A4E17'))
    elif t=='powder':
        bowl(q,TERRA);mound(q,'#FFFDF4',.6,.4,.5,False,.95)
        lumps(q,'#FFFDF4',12,.35,.05,.7,.15,1,.95)
    elif t=='baked':jar(q,'#D9A469',cloth='#C23B3B')
    elif t=='ryaz':glassof(q,'#D08F52',foam='#B8713A')
    elif t=='varen':
        glassof(q,'#E6B27C',1.1,.46);q.lathe([(0,1.0),(.3,1.0),(.41,.96)],mat('#B8722F',.4,bump=.5,col2='#7A4418',scale=5));return
        q.lathe([(0,0),(.36,0),(.5,.2),(.55,.5),(.45,.8),(.42,.95),(.48,1.02),(.43,1.02),(.38,.93),(0,.9)],TERRA)
        q.lathe([(0,.97),(.41,.95)],mat('#C98A4B',.4,bump=.4,col2='#8F5423'))
    elif t=='cream':
        q.lathe([(0,0),(.36,0),(.52,.2),(.54,.45),(.38,.8),(.36,.95),(.46,1.1),(.42,1.1),(.33,.96),(0,.94)],CERAM)
        q.lathe([(0,.98),(.36,1.0)],milkm('#FFF2D0'))
        bpy.ops.mesh.primitive_torus_add(major_radius=.24*q.k,minor_radius=.055*q.k,location=q.at((.58,0,.62)),rotation=(math.pi/2,0,0))
        o=bpy.context.object;o.data.materials.append(CERAM);[setattr(p,'use_smooth',True) for p in o.data.polygons]
    elif t=='skim':glassof(q,'#E4EEF6',1.3,.4,straight=True)
    elif t=='ice':
        q.k*=.86
        q.lathe([(0,0),(.07,.02),(.38,.85),(.36,.87),(0,.8)],mat('#D08A3E',.7,bump=.6,scale=14))
        q.ball(.4,milkm('#FFF4DC'),(0,0,1.02),.95,.5);q.ball(.31,mat('#E58FA2',.5,bump=.2),(-.05,0,1.46),.95,.5)
        q.ball(.08,mat('#B3152A',.15,coat=1),(-.05,-.05,1.8))
    elif t=='smet':bowl(q,CERAM);mound(q,'#FFFBF0',.6,.4,.35)
    elif t=='whip':
        q.lathe([(0,0),(.3,0),(.3,.04),(.06,.1),(.06,.28),(.45,.5),(.55,.72),(.52,.72),(.42,.52),(0,.4)],mat('#7FB3C8',.2,coat=.6))
        swirl(q,'#FFFDF6',.36,.62,4,.75)
    elif t=='masc':bowl(q,mat('#E8D9C0',.4,coat=.4));swirl(q,'#FFF6DF',.42,.45,3,.4)
    elif t=='pahta':jar(q,'#F8F0D6',cloth='#D9A83A')
    elif t=='butter':
        q.lathe([(0,0),(.7,0),(.86,.07),(.84,.09),(.68,.04),(0,.04)],mat('#F2F2EE',.2,coat=.5),sc_=(1,.75,1))
        b=mat('#F5C02E',.35,coat=.3);q.box((.85,.5,.46),b,(.12,.05,.05),(0,0,.12));q.box((.12,.5,.46),b,(-.52,-.08,.05),(0,-.45,.12))
        q.box((.12,.5,.46),b,(-.42,-.02,.05),(0,-.15,.12))
    elif t=='ghee':jar(q,'#F0B323')
    elif t=='prost':q.k*=1;glassof(q,'#FFFAEA',1.2,.45,foam='#FFFDF6')
    elif t=='tvorog':bowl(q,TERRA,.75);lumps(q,'#FFFBF0',75,.6,.12,.4,.5)
    elif t=='grain':bowl(q,mat('#5B8F6A',.3,coat=.4));lumps(q,'#FFFEF8',110,.56,.07,.42,.3,.4,.3)
    elif t=='syrok':
        c=mat('#3B1D10',.22,coat=.5);q.box((1.0,.42,.4),c,(.12,.1,0),(0,0,.2),.07)
        q.box((.5,.4,.38),c,(-.22,-.42,0),(0,0,-.25),.06);q.box((.04,.32,.3),mat('#FFF8E4',.7,bump=.5,scale=25),(.045,-.485,.04),(0,0,-.25),.01)
        q.box((.02,.32,.3),mat('#FFF8E4',.7,bump=.5,scale=25),(-.48,-.35,.04),(0,0,-.25),.005)
    elif t=='kefir':
        pr=[(0,.04),(.37,.04),(.39,.9),(.2,1.2),(0,1.2)];q.lathe(pr,milkm('#FDFBF2'))
        q.lathe([(0,0),(.4,0),(.43,.08),(.43,.9),(.23,1.25),(.22,1.42)],glass());q.lathe([(0,1.5),(.22,1.5),(.27,1.45),(.27,1.34)],mat('#3DA35D',.3,.8))
    elif t=='yog':
        q.lathe([(0,0),(.36,0),(.47,.75),(.5,.78),(.47,.8),(.42,.72),(0,.7)],mat('#F4F4F4',.3,coat=.5))
        mound(q,'#FFFCF4',.43,.72,.22)
        for a in range(5):q.ball(.085,mat('#34407E',.35),(.2*math.cos(a*1.26),.2*math.sin(a*1.26)-.05,.95))
    elif t=='greek':
        bowl(q,mat('#F0F3F7',.25,coat=.5));q.lathe([(.66,.38),(.7,.5)],mat('#2E66B5',.3));mound(q,'#FFFEFA',.6,.4,.5)
        q.lathe([(0,.93),(.1,.9),(.17,.82)],mat('#E39A16',.1,coat=1))
    elif t=='ayran':
        q.lathe([(0,0),(.3,0),(.4,.2),(.45,.8),(.43,.8),(0,.75)],mat('#C77B43',.28,1,bump=.25,scale=9))
        for i in range(34):
            a=random.random()*6.3;d=random.random()*.36;q.ball(.07+.05*random.random(),milkm(),(d*math.cos(a),d*math.sin(a),.8+.1*random.random()))
    elif t=='mats':
        q.lathe([(0,0),(.3,0),(.5,.25),(.5,.5),(.36,.75),(.4,.86),(.35,.86),(0,.8)],mat('#6B3F2A',.35,coat=.4));mound(q,'#FFFBEE',.36,.83,.14)
    elif t=='tan':
        glassof(q,'#F7F8F1',1.3,.4,straight=True)
        for i in range(6):q.ball(.1,mat('#3F8F3A',.6),(.1*math.cos(i),.12*math.sin(i)-.1,1.16),.3)
    elif t=='curd':
        bowl(q,mat('#C98B4E',.35,.9),.78,.55)
        for i in range(60):
            a=random.random()*6.3;d=.6*math.sqrt(random.random());s=.15
            q.box((s,s,s),mat('#FFF1C9',.4,coat=.3),(d*math.cos(a),d*math.sin(a),.42+.38*(1-(d/.6)**2)*random.random()**.5),(random.random()*3,random.random()*3,random.random()*3),.02)
    elif t=='whey':jar(q,'#DDE39A','#B9C0C4')
    elif t=='ricotta':
        q.lathe([(0,0),(.68,0),(.8,.06),(.78,.08),(0,.04)],mat('#7A9E6B',.3,coat=.4))
        n=14;prof=[(0,.66),(.36,.66),(.42,.6)]+[(.43+.012*i+(.02 if i%2 else 0),.6-i*.055) for i in range(1,10)]+[(.5,.05)]
        q.lathe(prof,mat('#FFFDF5',.75,bump=.5,scale=16))
    elif t=='brun':
        c=mat('#A9652B',.35,coat=.3);q.box((.9,.6,.55),c,(.15,.1,0),(0,0,.2));q.box((.6,.5,.04),c,(-.45,-.45,.0),(0,0,-.2),.01);q.box((.6,.5,.04),c,(-.36,-.4,.05),(0,0,.1),.01)
    elif t=='feta':
        c=mat('#FFFEF8',.7,bump=.4,scale=12);q.box((.85,.6,.4),c,(0,.15,0),(0,0,.2),.03);q.box((.6,.45,.34),c,(.05,.15,.4),(0,0,-.15),.03)
        for x,y,z in((-.62,.1,.1),(-.6,-.18,.1),(.12,.1,.82)):q.ball(.1,mat('#3A2740',.15,coat=1),(x,y,z),1.2)
        q.ball(.1,mat('#3C8A35',.4),(-.05,.1,.78),.25)
    elif t=='mozz':
        c=mat('#FFFEF9',.2,coat=.8)
        q.ball(.42,c,(-.25,.05,.38),.92);q.ball(.36,c,(.42,.0,.33),.92);q.ball(.28,c,(.08,-.45,.25),.92)
        for a in(-.5,.5):q.ball(.2,mat('#3C8A35',.4),(.05+a*.35,-.1,.82),.18)
    elif t=='camb':wheel(q,'#FBF8EE','#F6E3A8',.7,.3)
    elif t=='parm':wheel(q,'#C08A34','#F1D58A',.72,.62)
    elif t=='roq':wheel(q,'#E9E4D2','#F7F1DC',.68,.58,veins=True)
    elif t=='gouda':wheel(q,'#C4281F','#F4C042',.74,.45,holes=5)
    elif t=='proc':
        foil=mat('#D5DADF',.28,1,bump=.3,scale=5)
        for i,(a,p) in enumerate(((.3,(-.35,.1,0)),(-.5,(.25,.15,0)))):
            q.prism([(0,0),(.75,-.33),(.8,0),(.75,.33)],.3,foil,p if i else(-.55,.15,0),(0,0,a),.04)
            
        q.prism([(0,0),(.75,-.33),(.8,0),(.75,.33)],.27,mat('#F8CF62',.25,coat=.6),(-.35,-.4,0),(0,0,.1),.05)
        q.box((.3,.3,.01),mat('#C4281F',.4),(.0,.2,.31),(0,0,.3),.002)
