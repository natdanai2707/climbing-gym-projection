# 30 Nov fixes (Surf): 1) old-spiral remnants poking through the ground floor  2) risers closing the open steps between the
# front L2 terraces  3) L2 double door at (11.8, 97.6) made passable; collider hole in the L2 guard above the ground door at
# (8.55, 88.85) closed.  Shared spec for the glb, walk.json and Blender scene patches.
REMOVE=[(1.25,2.05,93.65,95.0,0.7,1.4),(10.8,11.06,78.7,80.1,0.8,1.2),(-0.5,0.55,73.36,73.46,0.85,1.25)]   # tris fully inside AND reaching below z 0.99
STEPS=[(74.9,3.4,3.6,1),(77.902,3.6,3.8,1),(82.4,3.8,4.0,1),(85.402,4.0,4.2,1),(100.618,4.0,4.2,-1),(103.62,3.8,4.0,-1),(108.118,3.6,3.8,-1),(111.12,3.4,3.6,-1)]  # high-deck edge y, low, high, direction to the high side
RISERS=[(-4.97,-1.99,min(y,y+s*0.006),max(y,y+s*0.006),lo,hi-0.018) for y,lo,hi,s in STEPS]
RED='(0.25, 0.025, 0.025)|0.75|0|0|0'
DOOR_L2=(11.16,12.48,97.4,97.85,4.25,6.4)
COL_ADD=[[8.2,8.7,-88.5,-88.4,3.6,5.05]]
