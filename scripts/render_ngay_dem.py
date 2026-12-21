import bpy, sys
a = sys.argv[sys.argv.index("--")+1:]
bpy.ops.wm.open_mainfile(filepath=a[0])
sc = bpy.context.scene
cam, out, spp, pct = a[1], a[2], int(a[3]), int(a[4])
mode = a[5] if len(a) > 5 else "night"
sc.cycles.samples = spp; sc.render.resolution_percentage = pct
sc.cycles.adaptive_threshold = 0.015
if len(a) > 7: sc.render.resolution_x, sc.render.resolution_y = int(a[6]), int(a[7])
over = cam in ("Cam_Tong_the", "Cam_Mat_bang")
for o in bpy.data.collections["Tran"].objects: o.hide_render = over
if over:
    for o in bpy.data.collections["Hoc_tran_thach_cao"].objects: o.hide_render = True
bg = sc.world.node_tree.nodes["Background"]
city = bpy.data.collections["05_Phong_nen_dem"].objects
if mode == "night":
    bpy.data.objects["Mat_troi"].hide_render = True
    for o in bpy.data.objects:
        if o.name.startswith("AS_"): o.hide_render = True
    bg.inputs["Color"].default_value = (0.012, 0.02, 0.05, 1); bg.inputs["Strength"].default_value = 1.0
    sc.view_settings.look = 'AgX - Medium High Contrast'
    sc.view_settings.exposure = float(a[8]) if len(a) > 8 else 0.0
    sc.view_settings.use_white_balance = True
    sc.view_settings.white_balance_temperature = float(a[9]) if len(a) > 9 else 4300
else:
    for o in city: o.hide_render = True
sc.camera = bpy.data.objects[cam]
sc.render.filepath = out
bpy.ops.render.render(write_still=True)
