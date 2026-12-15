"""DiceLab. Original procedural leather-and-brass dice cup.
Use Blender 5.2 background mode. blender -b -t 5 -P cup.py -- home 0 1 2 3 4 5
Optional env variables PIXELS, SAMPLES and PREFIX.
"""
import bpy,sys,os,math
from math import sin,cos,pi,tau,radians,sqrt
from mathutils import Vector
from pathlib import Path
D=Path(__file__).resolve().parent
bpy.ops.wm.read_factory_settings(use_empty=True)
s=bpy.context.scene
s.render.engine='CYCLES'
s.render.film_transparent=True
s.render.image_settings.file_format='PNG'
s.render.image_settings.color_mode='RGBA'
s.render.image_settings.color_depth='8'
s.render.resolution_x=int(os.getenv('PIXELS',600))
s.render.resolution_y=round(s.render.resolution_x*11/12)
s.render.resolution_percentage=100
s.cycles.samples=int(os.getenv('SAMPLES',48))
s.cycles.max_bounces=3
s.cycles.glossy_bounces=2
s.cycles.diffuse_bounces=1
s.cycles.use_denoising=True
s.cycles.use_adaptive_sampling=True
s.cycles.adaptive_threshold=.02
s.cycles.seed=22
s.cycles.pixel_filter_type='BLACKMAN_HARRIS'
s.cycles.filter_width=1.25
s.view_settings.view_transform='AgX'
s.view_settings.look='AgX - High Contrast'
s.view_settings.exposure=-.34
world=bpy.data.worlds.new('A dim room')
s.world=world
world.use_nodes=True
world.node_tree.nodes.get('Background').inputs['Color'].default_value=(.098,.082,.076,1)
def obj(name,data):
    o=bpy.data.objects.new(name,data)
    s.collection.objects.link(o)
    return o
c=obj('Lens',bpy.data.cameras.new('Lens'))
s.camera=c
c.data.type='ORTHO'
c.data.ortho_scale=2.24
c.location=(0,-8,.622+8*math.tan(radians(18)))
c.rotation_euler=(radians(72),0,0)
def area(name,xyz,w,h,energy,col,tgt=(0,0,.7)):
    a=bpy.data.lights.new(name,'AREA')
    o=obj(name,a);o.location=xyz
    a.energy=energy
    a.shape='RECTANGLE';a.size=w;a.size_y=h;a.color=col
    o.rotation_euler=(Vector(tgt)-o.location).to_track_quat('-Z','Y').to_euler()
area('Warm key',(-3.25,-2.45,2.35),1.32,3.6,277,(1,.78,.57))
area('Strip',(-4,-.44,1.15),.58,3.7,47,(1,.77,.57))
area('Brass',(-.41,-4.1,.81),1.4,1.85,27,(1,.87,.69))
area('Sky',(2.3,1.85,2.55),.83,2.95,215,(.49,.72,1))
area('Glint',(2.3,-.97,1.7),.22,2.9,20,(.88,.83,1))
area('Canopy',(-1.65,2.44,3.6),3.35,.75,140,(1,.71,.43))
area('Felt',(-1,-.25,-1.5),3,2,10,(.23,.65,.52))
area('Crown',(-.65,3.5,1.9),1.25,.44,11,(1,.87,.59))
def rgb(hex):
    return tuple(((int(hex[i:i+2],16)/255+.055)/1.055)**2.4 for i in range(0,6,2))+(1.,)
def mat(name,color,metal=0,rough=.4):
    m=bpy.data.materials.new(name);m.use_nodes=True
    q=m.node_tree.nodes.get('Principled BSDF')
    q.inputs['Base Color'].default_value=rgb(color)
    q.inputs['Metallic'].default_value=metal;q.inputs['Roughness'].default_value=rough
    return m
def leather(name,factor):
    m=mat(name,'99392f',.01,.365)
    nt=m.node_tree;nodes=nt.nodes;links=nt.links
    q=nodes.get('Principled BSDF')
    uv=nodes.new('ShaderNodeTexCoord').outputs['Object']
    def noise(scale,detail):
        n=nodes.new('ShaderNodeTexNoise')
        n.inputs['Scale'].default_value=scale
        n.inputs['Detail'].default_value=detail
        links.new(uv,n.inputs['Vector'])
        return n.outputs['Fac']
    pattern=noise(6,4)
    diffuse=nodes.new('ShaderNodeValToRGB')
    links.new(pattern,diffuse.inputs[0])
    links.new(diffuse.outputs[0],q.inputs['Base Color'])
    grain=noise(79,2)
    dimple=nodes.new('ShaderNodeTexVoronoi')
    dimple.inputs['Scale'].default_value=53.
    dimple.feature='DISTANCE_TO_EDGE'
    links.new(uv,dimple.inputs['Vector'])
    bumps=nodes.new('ShaderNodeMath');bumps.operation='ADD'
    links.new(grain,bumps.inputs[0]);links.new(dimple.outputs[0],bumps.inputs[1])
    b=nodes.new('ShaderNodeBump')
    b.inputs['Strength'].default_value=.76;b.inputs['Distance'].default_value=.0058
    links.new(bumps.outputs[0],b.inputs['Height']);links.new(b.outputs['Normal'],q.inputs['Normal'])
    q.inputs['Specular IOR Level'].default_value=.28
    q.inputs['Coat Weight'].default_value=.11
    q.inputs['Coat Roughness'].default_value=.214
    def style(hex):
        for e,f,k in zip(diffuse.color_ramp.elements,[.72,1.25],[.245,.755]):
            e.color=tuple(n*f*factor for n in rgb(hex)[:3])+(1.,)
            e.position=k
    return m,style
body,setbody=leather('Saddle leather',1.)
trim,settrim=leather('Dark piping',.34)
brass=mat('Hand burnished brass','ecad50',.925,.215)
light=mat('Chased highlights','ffda83',.82,.246)
field=mat('Dark enamel','141216',.38,.27)
shade=mat('Antique brass','a66428',.91,.27)
black=mat('Foot','130c0b',.13,.475)
thread=mat('Saddle thread','dea655',.23,.47)
def mesh(name,vs,fs,m,smooth=True,bevel=0):
    data=bpy.data.meshes.new(name)
    data.from_pydata(vs,[],fs)
    data.materials.append(m);data.update()
    if smooth:
        for p in data.polygons:p.use_smooth=True
    o=obj(name,data)
    if bevel:
        b=o.modifiers.new('Bevel','BEVEL');b.width=bevel;b.segments=3;b.harden_normals=True
        o.modifiers.new('Polish','WEIGHTED_NORMAL')
    return o
def turn(label,coords,m,closed=False):
    # Cross section from the foot upward, around to center
    n=160
    pts=[(r*sin(tau*i/n),-r*cos(tau*i/n),z) for r,z in coords for i in range(n)]
    faces=[]
    for j in range(len(coords)-int(not closed)):
        a=j*n;b=((j+1)%len(coords))*n
        for i in range(n):
            h=(i+1)%n
            faces.append((a+i,a+h,b+h,b+i))
    return mesh(label,pts,faces,m)
def roll(z,r,t,m,height=None):
    h=height or t
    turn('Bead',[(r+t*cos(tau*i/12),z+h*sin(tau*i/12)) for i in range(12)],m,True)
def band(z,r,t,h,m):
    turn('Collar',[(r-.025,z-h),(r-t,z-h),(r-t*.38,z-h+t*.12),(r,z-h+t*.5),(r+t*.10,z-h+t),(r+t*.10,z+h-t),(r,z+h-t*.5),(r-t*.38,z+h-t*.12),(r-t,z+h),(r-.025,z+h)],m,True)
def radius(z):return .97-.187*z
turn('Wrapped body',[(.001,.065),(.95,.065)]+[(radius(z),z) for z in [.1,.17,.24,.6,.9,1.18,1.25,1.3]]+[(.70,1.32),(.689,1.323),(.665,1.328),(.6,1.33),(.002,1.33)],body)
turn('Dark center',[(.671,1.3315),(.001,1.3315)],trim)
turn('Mouth',[(.001,.003),(.967,.003),(.988,.006),(.996,.012),(1,.023),(1,.04),(.991,.054),(.932,.064),(.001,.064)],black)
band(.09,.993,.014,.047,trim)
band(.105,.997,.008,.019,brass)
roll(.059,.991,.006,shade)
band(.171,.977,.013,.043,brass)
roll(.171,.979,.004,shade)
roll(.217,.946,.009,trim)
roll(.228,.934,.007,brass)
roll(.269,.919,.004,trim)
roll(1.077,.768,.004,trim)
roll(1.12,.766,.006,brass)
roll(1.14,.762,.011,trim)
band(1.188,.785,.01,.038,brass)
roll(1.183,.787,.0045,shade)
turn('Rolled crown',[(.72,1.215),(.764,1.22),(.775,1.232),(.772,1.267),(.763,1.317),(.747,1.341),(.721,1.346),(.691,1.331),(.674,1.32),(.681,1.295),(.72,1.215)],trim)
band(1.261,.777,.008,.015,brass)
roll(1.325,.747,.013,brass)
roll(1.33,.678,.011,brass)
roll(1.33,.623,.004,trim)
def uv(a,z,d=0):
    r=radius(z)+d
    return r*sin(a),-r*cos(a),z
def stroke(lines,thick,m,cyclic=False):
    crv=bpy.data.curves.new('Piping','CURVE')
    crv.dimensions='3D';crv.resolution_u=1
    crv.bevel_depth=thick;crv.bevel_resolution=2
    crv.materials.append(m)
    crv.use_fill_caps=True
    for line in lines:
        sp=crv.splines.new('POLY')
        sp.points.add(len(line)-1)
        sp.use_cyclic_u=cyclic
        for p,xyz in zip(sp.points,line):p.co=(*xyz,1)
    return obj('Piping',crv)
# Saddle-stitch seams
for z in [.253,1.094]:
    n=round(tau*radius(z)/.046)
    stroke([[uv((i+j/4*.64)*tau/n,z+.001*j,.0005+sin(j*pi/4)*.0025) for j in range(5)] for i in range(n)],.00475,thread)
for a in [-.97,.97]:
    stroke([[uv(a,.22,.001),uv(a,1.13,.001)]],.008,trim)
    for side in [-.026,.026]:
        stroke([[uv(a+side+.001*j,.275+(i+j*.165)*.043,.001+sin(pi*j/4)*.003) for j in range(5)] for i in range(19)],.0045,thread)
def xy(a,r,z):return r*sin(a),-r*cos(a),z
stroke([[xy((i+j*.65)*tau/85,.65,1.33) for j in (0,.5,1)] for i in range(85)],.0055,thread)
# Stamped radial crown
stroke([[xy(tau*i/24,.39,1.332),xy(tau*i/24,.535 if i%3==0 else .48,1.332)] for i in range(24)],.004,brass)
roll(1.331,.35,.008,brass)
roll(1.331,.31,.004,brass)

def front(x,y,d):
    z=.67+y-.183*d
    return x,-radius(z)-d,z
def deck(x,y,d):
    return x,y,1.331+d
def plaque(points,d1,d2,m,bevel=.004,fn=front):
    # points ccw in image plane
    a=sum(x*v-u*y for (x,y),(u,v) in zip(points,points[1:]+points[:1]))
    if a<0:points=points[::-1]
    n=len(points)
    vs=[fn(x,y,z) for z in (d1,d2) for x,y in points]
    fs=[tuple(reversed(range(n))),tuple(range(n,2*n))]
    for i in range(n):
        j=(i+1)%n
        fs.append((i,j,n+j,n+i))
    return mesh('Embossed seal',vs,fs,m,False,bevel)
def star(r,n=4):
    return [(sin(i*pi/n)*r*(.24 if i%2 else 1),cos(i*pi/n)*r*(.24 if i%2 else 1)) for i in range(2*n)]
plaque(star(.256,4),-.006,.009,brass,.003,deck)
def regular(r,n):
    return [(r*sin(tau*i/n),r*cos(tau*i/n)) for i in range(n)]
def diamond(r):
    return [(0,r),(r*.91,0),(0,-r),(-r*.91,0)]
def contour(pts):
    # follow the wall surface
    return [uv((u+(x-u)*k/24)/.845,.67+v+(y-v)*k/24,.003) for (u,v),(x,y) in zip(pts,pts[1:]+pts[:1]) for k in range(24)]
for side in [-1,1]:
    shape=[(-.202,side*.20),(0,side*.382),(.202,side*.20)]
    stroke([contour(shape)[:49]],.007,brass)

for side in [-1,1]:
    for offset in [-1,0,1]:
        z=.67+offset*.044
        stroke([[uv(side*(.452-abs(offset)*.029+k*.008),z,.0045) for k in range(38-abs(offset)*6)]],.0055 if offset else .0105,brass)
    stroke([[uv(side*.420,.67,.004),uv(side*.388,.69,.004),uv(side*.356,.67,.004),uv(side*.417,.65,.004)]],.007,light,True)
    stroke([[uv(side*.86,.67,.006),uv(side*.828,.72,.006),uv(side*.796,.67,.006),uv(side*.828,.62,.006)]],.009,brass,True)
plaque(regular(.287,6),-.055,.002,shade,.011)
plaque(regular(.28,6),-.003,.019,brass,.012)
plaque(regular(.253,6),.018,.029,field,.005)
stroke([[front(x,y,.031) for x,y in regular(.232,6)]],.004,light,True)
def die_face(mid,u,v,marks,metal):
    def to(a,b):
        return mid[0]+a*u[0]+b*v[0],mid[1]+a*u[1]+b*v[1]
    plate=[to(a,b) for a,b in ((-1,-1),(1,-1),(1,1),(-1,1))]
    plaque(plate,.023,.049,metal,.008)
    for a,b in marks:
        plaque([to(a+.246*sin(tau*k/24),b+.246*cos(tau*k/24)) for k in range(24)],.048,.0502,field,.0007)
R=.195; h=R*sqrt(3)/2
# top, left two, right three
die_face((0,R*.563),(h*.465,R*.233),(-h*.465,R*.233),[(0,0)],light)
die_face((-h*.553,-R*.285),(h*.465,-R*.233),(0,R*.465),[(-.44,.44),(.44,-.44)],brass)
die_face((h*.553,-R*.285),(h*.465,R*.233),(0,R*.465),[(-.5,-.5),(0,0),(.5,.5)],mat('Matte gold','cd8833',.85,.315))
palette={
    'home':'8a1d18',
    '0':'112e4a',
    '1':'1c51a3',
    '2':'97284e',
    '3':'0c6a6d',
    '4':'683894',
    '5':'777226',
}
slots=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else list(palette)
for slot in slots:
    setbody(palette[slot]);settrim(palette[slot])
    s.render.filepath=str(D/(os.getenv('PREFIX','')+slot+'.png'))
    bpy.ops.render.render(write_still=True)

