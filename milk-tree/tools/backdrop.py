"""Renders blurred background trees (assets/trees.webp) and the forest panorama (assets/forest.jpg)."""
import bpy,math,random,os,sys
import numpy as np, cv2
from mathutils import Vector,noise
A=os.path.dirname(os.path.abspath(__file__))+'/../assets/'
def tree(kind,seed):
    bpy.ops.wm.read_factory_settings(use_empty=True);sc=bpy.context.scene;random.seed(seed)
    def mt(c,r=.8):
        m=bpy.data.materials.new('m');m.use_nodes=True;b=next(n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED');b.inputs['Base Color'].default_value=(*c,1);b.inputs['Roughness'].default_value=r;return m
    bark=mt((.09,.055,.035));gr=[mt(c) for c in((.06,.16,.05),(.1,.22,.06),(.17,.28,.07),(.04,.11,.05))]
    def cone(p,q,a,b,m):
        d=Vector(q)-Vector(p);bpy.ops.mesh.primitive_cone_add(vertices=10,radius1=a,radius2=b,depth=d.length,location=(Vector(p)+Vector(q))/2);o=bpy.context.object;o.rotation_euler=d.to_track_quat('Z','Y').to_euler();o.data.materials.append(m)
    v=[];f=[];mi=[]
    def leaf(p,s,m):
        a=Vector([random.gauss(0,1) for _ in range(3)]).normalized();b=a.orthogonal().normalized();p=Vector(p);o=len(v)
        v.extend([p-a*s,p+b*s*.5,p+a*s,p-b*s*.5]);f.append((o,o+1,o+2,o+3));mi.append(m)
    cone((0,0,0),(0,0,7 if kind else 9.4),.38,.1,bark)
    if kind:
        for _ in range(34):
            a=random.random()*6.28;z=random.uniform(3.6,9);w=3.1*math.sqrt(max(.05,1-((z-6)/3.6)**2));r=w*random.uniform(.3,1);c=Vector((r*math.cos(a),r*math.sin(a),z))
            cone((0,0,max(2.4,z-2.4)),c,.1,.03,bark)
            for _ in range(330):
                d=Vector([random.gauss(0,.55) for _ in range(3)]);leaf(c+d,.16,random.choice([0,0,1,1,2,3]))
    else:
        for i in range(26):
            z=1.4+i*.33;R=2.5*(1-i/26.5)+.12
            for j in range(13):
                a=j/13*6.28+i*.7
                for k in range(34):
                    t=random.random();leaf((R*t*math.cos(a)+random.gauss(0,.1),R*t*math.sin(a)+random.gauss(0,.1),z-.5*t*t*R*.5+random.gauss(0,.07)),.15,random.choice([0,3,3,1]))
    me=bpy.data.meshes.new('l');me.from_pydata(v,[],f);ob=bpy.data.objects.new('l',me);sc.collection.objects.link(ob)
    for m in gr:me.materials.append(m)
    me.polygons.foreach_set('material_index',mi)
    cam=bpy.data.cameras.new('c');c=bpy.data.objects.new('c',cam);sc.collection.objects.link(c);sc.camera=c;cam.type='ORTHO';cam.ortho_scale=11.5;c.location=(0,-30,5.1);c.rotation_euler=(math.pi/2,0,0)
    l=bpy.data.lights.new('s','SUN');l.energy=5;l.color=(1,.87,.66);o=bpy.data.objects.new('s',l);o.rotation_euler=(.75,-.55,0);sc.collection.objects.link(o)
    w=bpy.data.worlds.new('w');sc.world=w;w.use_nodes=True;next(n for n in w.node_tree.nodes if n.type=='BACKGROUND').inputs[0].default_value=(.35,.5,.55,1)
    sc.render.engine='CYCLES';sc.cycles.samples=16;sc.cycles.use_denoising=False;sc.render.film_transparent=True;sc.render.resolution_x=sc.render.resolution_y=512;sc.render.image_settings.color_mode='RGBA';sc.view_settings.view_transform='Standard';sc.render.filepath='/tmp/bt.png';bpy.ops.render.render(write_still=True)
    im=cv2.imread('/tmp/bt.png',-1).astype('f4')/255;im[...,:3]*=im[...,3:]
    return im
T=[tree(1,1),tree(0,2),tree(1,7),tree(0,9)]
def blur(i,s):return cv2.GaussianBlur(i,(0,0),s)
def unp(i):
    o=i.copy();o[...,:3]/=np.maximum(i[...,3:],1e-3);return(o.clip(0,1)*255).astype('u1')
cv2.imwrite(A+'trees.webp',unp(np.hstack([blur(t,5) for t in T])),[cv2.IMWRITE_WEBP_QUALITY,82])
# equirectangular panorama: sky, mist, layered treeline; wraps around horizontally
W,H=4096,2048;y=np.linspace(0,1,H)[:,None,None]
def bgr(h):return np.array([int(h[i:i+2],16)/255 for i in(5,3,1)])
stops=[(0,'#4F8FB5'),(.25,'#86B9CE'),(.4,'#C4DCDA'),(.5,'#F1EACB'),(.505,'#8AA763'),(.6,'#648A49'),(1,'#46663A')]
col=np.stack([np.interp(y[:,0,0],[s[0] for s in stops],[bgr(s[1])[c] for s in stops]) for c in range(3)],-1)[:,None]
P=np.repeat(col,W,1).astype('f4');rng=np.random.default_rng(3)
x=np.linspace(0,1,W);sun=np.exp(-(((np.abs(x-.66)+0)/.1)**2))[None,:,None]*np.exp(-((y-.43)/.13)**2);P+=(sun*np.array([.1,.2,.26])).astype('f4')
mist=bgr('#E3E9D2')
for size,n,fog,b,base in((110,210,.7,4,.502),(160,150,.5,5,.505),(230,90,.3,7,.51)):
    L=np.zeros((H,W,4),'f4')
    for i in range(n):
        s=int(size*rng.uniform(.75,1.25));t=cv2.resize(T[rng.integers(4)],(s,s),interpolation=cv2.INTER_AREA)
        if rng.random()<.5:t=t[:,::-1]
        x0=int((i+rng.random())*W/n);y0=int(base*H)-int(s*.955);ix=(x0+np.arange(s))%W;r=L[y0:y0+s][:,ix];L[y0:y0+s,ix]=r*(1-t[...,3:])+t
    pad=64;L=blur(np.hstack([L[:,-pad:],L,L[:,:pad]]),b)[:,pad:-pad]
    a=L[...,3:];P=P*(1-a)+L[...,:3]*(1-fog)+a*mist.astype('f4')*fog
g=np.exp(-((y-.505)/.022)**2)*.55;P=P*(1-g)+mist*g
P=np.hstack([P[:,-64:],P,P[:,:64]]).astype('f4');P=blur(P,5)[:,64:-64]+rng.normal(0,.004,(H,W,1))
cv2.imwrite(A+'forest.jpg',(P.clip(0,1)*255).astype('u1'),[cv2.IMWRITE_JPEG_QUALITY,80])
