"""Build the presentation scenes with Blender 5.3. See SKILL.md."""
from pathlib import Path
from collections import defaultdict
import math
import os
import bpy
import numpy as np
from mathutils import Vector

HERE = Path(os.getenv("MOLECULE_DATA", Path.cwd()))
OUT = Path(os.getenv("MOLECULE_OUTPUT", Path.cwd())).resolve()
OUT.mkdir(exist_ok=True, parents=True)
TAU = 2 * math.pi
REPEAT = 8.2
HEIGHT = 32
COUNT = int(os.getenv("MT_DIMERS", "13"))
if COUNT < 13:
    raise ValueError("The three-motor composition needs at least thirteen dimers per protofilament")

def material(name, rgb):
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*rgb, 1)
    m.use_nodes = True
    bs = m.node_tree.nodes.get("Principled BSDF")
    bs.inputs["Base Color"].default_value = (*rgb, 1)
    bs.inputs["Roughness"].default_value = .37
    return m

def collection(name, linked=True):
    c = bpy.data.collections.new(name)
    if linked:
        bpy.context.scene.collection.children.link(c)
    return c

def object_in(c, name, data=None):
    o = bpy.data.objects.new(name, data)
    c.objects.link(o)
    return o

def asset(data, desc):
    data.asset_mark()
    data.asset_data.description = desc

def tube(c, name, pts, radius, mat):
    data = bpy.data.curves.new(name, "CURVE")
    data.dimensions = '3D'
    data.bevel_depth = radius
    data.bevel_resolution = 4
    data.use_fill_caps = True
    spline = data.splines.new("POLY")
    spline.points.add(len(pts)-1)
    for p, v in zip(spline.points, pts):
        p.co = (*v, 1)
    data.materials.append(mat)
    return object_in(c, name, data)

def face_mesh(name, verts, faces, mat):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    mesh.materials.append(mat)
    return mesh

def aim(o, target):
    o.rotation_euler = (Vector(target)-o.location).to_track_quat('-Z','Y').to_euler()

def studio(span, target, direction, floor=True):
    sc = bpy.context.scene
    c = collection("Studio • orthographic")
    vec = Vector(direction).normalized()
    cam = object_in(c, "Camera", bpy.data.cameras.new("Orthographic"))
    cam.location = Vector(target) + vec*span*2
    aim(cam,target)
    cam.data.type = 'ORTHO'
    cam.data.ortho_scale = span
    cam.data.clip_start = .01
    cam.data.clip_end = span*10
    sc.camera = cam
    if floor:
        m = material("Substrate • porcelain", (.71,.77,.79))
        q = span*5
        object_in(c, "Substrate • z = 0 nm", face_mesh("Plane",[(-q,-q,0),(q,-q,0),(q,q,0),(-q,q,0)],[(0,1,2,3)],m))
    for name, delta, power, size in [
        ("Softbox",(-.4,-.7,1.2),25,.85),("Edge",(.15,.7,.9),33,.65),("Fill",(.8,-.4,.45),10,.65)]:
        l = bpy.data.lights.new(name, 'AREA')
        l.energy = span**2 * power * .56
        l.shape = 'DISK'
        l.size = size*span
        o = object_in(c,name,l)
        o.location = Vector(target)+span*Vector(delta)
        aim(o,target)
    sc.world = bpy.data.worlds.new("Studio ambient")
    sc.world.use_nodes = True
    sc.world.node_tree.nodes.get("Background").inputs[0].default_value = (.72,.8,.9,1)
    sc.world.node_tree.nodes.get("Background").inputs[1].default_value = .38
    sc.render.engine='CYCLES'
    sc.cycles.samples=48
    sc.cycles.use_denoising=True
    sc.render.resolution_x,sc.render.resolution_y=2560,1440
    sc.render.resolution_percentage=100
    sc.render.film_transparent=not floor
    sc.view_settings.view_transform='AgX'
    sc.view_settings.look='AgX - Medium High Contrast'
    sc.render.fps=24
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type=='VIEW_3D':
                area.spaces.active.region_3d.view_perspective='CAMERA'
                area.spaces.active.overlay.show_overlays=False

def save(name):
    sc=bpy.context.scene
    sc['Model units']='1 Blender unit = 1 nm'
    bpy.context.preferences.filepaths.save_version=0
    sc.render.filepath='//'+name+'_'
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/(name+'.blend')), compress=True)

def glide():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc=bpy.context.scene
    sc.name="Surface gliding • minus end leads"
    mats={k:material(n,rgb) for k,n,rgb in [
        ('A','α tubulin • jade',(.045,.40,.42)),('B','β tubulin • blue',(.062,.22,.36)),
        ('K','Kinesin • amber',(.93,.35,.055))]}
    other=material("Kinesin partner • apricot",(.99,.56,.15))
    tether=material("Coiled coil • copper",(.48,.15,.045))
    unit=collection("αβ • 3J8Y dimer",False)
    meshes={}
    centers={}
    for k in mats:
        data=np.load(HERE/'envelopes'/f'{k}.npz')
        center=data['v'].mean(axis=0)
        centers[k]=Vector(center)
        mesh=face_mesh(k,data['v']-center,data['f'],mats[k])
        mesh.polygons.foreach_set('use_smooth', np.ones(len(mesh.polygons),dtype=bool))
        meshes[k]=mesh
        if k!='K':
            o=object_in(unit,mats[k].name,mesh)
            o.location=center-Vector((0,0,-10.45))
            asset(o,'3J8Y • smoothed chain envelope, nm')
    asset(unit,'Alpha/beta pair. Local +X points towards the plus end.')
    mt=collection("Microtubule • 13 protofilaments",False)
    asset(mt,'13:3 lattice segment, plus end along +X. Origin at lumen centre.')
    for pf in range(13):
        a=TAU*pf/13
        offset=-1.5*REPEAT*pf/13
        offset=(offset+REPEAT/2)%REPEAT-REPEAT/2
        for j in range(COUNT):
            o=object_in(mt,f"PF {pf+1:02d} • dimer {j+1:02d}")
            o.instance_type='COLLECTION'
            o.instance_collection=unit
            o.empty_display_size=.35
            o.rotation_euler.x=a
            o.location=((j-(COUNT-1)/2)*REPEAT+offset,10.45*math.sin(a),-10.45*math.cos(a))
    scene_parts=collection("Filament motion")
    mtobj=object_in(scene_parts,'Microtubule • translates toward −X')
    mtobj.instance_type='COLLECTION'
    mtobj.instance_collection=mt
    mtobj.location.z=HEIGHT
    # Four illustrative steps. Offset the initial segment for symmetric framing.
    travel=4*REPEAT
    sc.frame_end=97
    body_length=(COUNT-1)*REPEAT
    for frame in range(1,98):
        t=(frame-1)/24
        mtobj.location.x=travel/2-t*REPEAT
        mtobj.keyframe_insert(data_path='location',frame=frame)
    for i in (-1,0,1):
        c=collection(f"Motor {i+2} • fixed base")
        start=(i*3 + (0.5 if COUNT%2==0 else 0))*REPEAT
        fork=Vector((start+centers['K'].x+REPEAT/2,0,HEIGHT-18.0))
        for idx,mat in enumerate((tether,other)):
            points=[]
            for j in range(91):
                z=fork.z*j/90
                angle=z*TAU/5.4 + math.pi*idx
                points.append((fork.x+.46*math.cos(angle),.46*math.sin(angle),z))
            tube(c,'Stalk • schematic helix',points,.32,mat)
        for idx,mat in enumerate((mats['K'],other)):
            head=object_in(c,f'Head {idx+1} • 3J8Y K',meshes['K'])
            head.material_slots[0].link='OBJECT'
            head.material_slots[0].material=mat
            neck=tube(c,'Neck linker • schematic',[(0,0,0),(0,0,1)],.29,mat)
            for frame in range(1,98):
                t=(frame-1)/24
                step=min(int(t),3)
                phase=t-step
                stepping=(step%2==idx)
                site=idx+2*((step+1-idx)//2)
                # The two bound positions straddle the anchored stalk.
                advance=(1-math.cos(math.pi*phase)) if stepping else 0
                lift=math.sin(math.pi*phase)**2 if stepping else 0
                delta=Vector((start+(site+advance-t)*REPEAT,(-1 if idx else 1)*4.8*lift,HEIGHT-2.1*lift))
                head.location=centers['K']+delta
                # Last resolved C-alpha, chain K residue 334.
                tip=Vector((5.3119,.9516,-14.8653))+delta
                neck.location=fork
                neck.rotation_euler=(tip-fork).to_track_quat('Z','Y').to_euler()
                neck.scale.z=(tip-fork).length
                head.keyframe_insert(data_path='location',frame=frame)
                for prop in ('rotation_euler','scale'):
                    neck.keyframe_insert(data_path=prop,frame=frame)
    sc.frame_set(49)
    studio(max(body_length+52,140),(1,0,22),(0.56,-1,.32))
    sc['Motion']='Illustrative slowed hand-over-hand kinematics, 8.2 nm per step. +X is the plus end.'
    cam=sc.camera.copy()
    cam.data=sc.camera.data.copy()
    cam.name="Motor contact"
    sc.camera.users_collection[0].objects.link(cam)
    cam.data.ortho_scale=44
    target=Vector((6,0,17))
    cam.location=target+Vector((12,-80,2))
    aim(cam,target)
    motor=collection("Kinesin • anchored pair",False)
    for o in bpy.data.collections["Motor 2 • fixed base"].objects:
        part=o.copy()
        part.animation_data_clear()
        motor.objects.link(part)
        if o.name.startswith("Head 1"):
            asset(part,"Static kinesin-1 head, 3J8Y chain K. Local origin at envelope centre.")
    motor.instance_offset=(centers['K'].x+REPEAT/2,0,0)
    asset(motor,"Two modelled heads and schematic linkers/stalk. Place the collection origin on the substrate.")
    save('Gliding')

def dna():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc=bpy.context.scene
    sc.name='B-DNA • Dickerson–Drew dodecamer'
    strands=[material("Backbone • indigo",(.12,.18,.43)),material("Backbone • cyan",(.03,.48,.49))]
    bases={b:material(b,col) for b,col in [('DA',(.94,.49,.11)),('DT',(.87,.28,.21)),('DG',(.15,.56,.48)),('DC',(.37,.47,.83))]}
    residues=defaultdict(dict)
    for row in (HERE/"coordinates/1BNA.pdb").read_text().splitlines():
        if row.startswith('ATOM'):
            x,y,z=[float(row[i:i+8])/10 for i in (30,38,46)]
            x,y,z=x-1.47,y-2.1,z-.88
            # Rotate the physical helix in the image plane; preserve chirality.
            angle=math.radians(57)
            pos=(x*math.cos(angle)+z*math.sin(angle),y,z*math.cos(angle)-x*math.sin(angle))
            residues[row[21],int(row[22:26]),row[17:20].strip()][row[12:16].strip()]=pos
    group=collection("B-DNA • 1BNA • 12 bp")
    asset(group,'1BNA. Two antiparallel strands. Coordinates in nm.')
    def plate(name,pts,mat,thickness):
        o=object_in(group,name,face_mesh(name,pts,[list(range(len(pts)))],mat))
        s=o.modifiers.new("Ring thickness","SOLIDIFY")
        s.thickness=thickness
        s.offset=0
        b=o.modifiers.new("Soft edges","BEVEL")
        b.width=.014
        b.segments=3
        o.modifiers.new("Face normals","WEIGHTED_NORMAL")
    for ci,chain in enumerate('AB'):
        trace=[]
        for (ch,n,b),at in residues.items():
            if ch!=chain: continue
            label=f'{ch}{n:02d} {b}'
            trace += [at[key] for key in ("P","C4'") if key in at]
            plate(label+" sugar",[at[key] for key in ("C4'","O4'","C1'","C2'","C3'")],strands[ci],.07)
            purine=b in ('DA','DG')
            outline='N9 C8 N7 C5 C6 N1 C2 N3 C4' if purine else 'N1 C2 N3 C4 C5 C6'
            plate(label+" base",[at[key] for key in outline.split()],bases[b],.092)
            substituents={'DA':[('C6','N6')],'DT':[('C4','O4'),('C2','O2')],
                          'DG':[('C6','O6'),('C2','N2')],'DC':[('C4','N4'),('C2','O2')]}
            for ring_atom,outer_atom in substituents[b]:
                tube(group,label+" exocyclic bond",[at[ring_atom],at[outer_atom]],.035,bases[b])
            tube(group,label+" glycosidic bond",[at["C1'"],at["N9" if purine else "N1"]],.048,strands[ci])
        curve=bpy.data.curves.new("Backbone "+chain,"CURVE")
        curve.dimensions="3D"
        curve.bevel_depth=.085
        curve.bevel_resolution=5
        curve.use_fill_caps=True
        spline=curve.splines.new('BEZIER')
        spline.bezier_points.add(len(trace)-1)
        for point,xyz in zip(spline.bezier_points,trace):
            point.co=xyz
            point.handle_left_type=point.handle_right_type="AUTO"
        curve.materials.append(strands[ci])
        object_in(group,"Sugar–phosphate backbone "+chain,curve)
    # Dashed Watson–Crick contacts use the experimental donor/acceptor positions.
    hydrogen=material("Hydrogen bonds • graphite",(.20,.24,.28))
    for (ch,n,b),at in residues.items():
        if ch!='A': continue
        partner_key=next(key for key in residues if key[0]=='B' and key[1]==25-n)
        partner=residues[partner_key]
        pairs={'DA':[('N6','O4'),('N1','N3')],'DT':[('O4','N6'),('N3','N1')],
               'DG':[('O6','N4'),('N1','N3'),('N2','O2')],'DC':[('N4','O6'),('N3','N1'),('O2','N2')]}
        for first,second in pairs[b]:
            a,end=Vector(at[first]),Vector(partner[second])
            for j in range(3):
                tube(group,f"Pair {n:02d} • H bond",[a.lerp(end,(j+.1)/3),a.lerp(end,(j+.65)/3)],.018,hydrogen)
    studio(6.65,(0,0,0),(.02,-1,.17),False)
    save('DNA')
if __name__=="__main__":
    glide()
    dna()
