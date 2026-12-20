import bpy,sys
fs=[int(x) for x in sys.argv[sys.argv.index("--")+1:]] if "--" in sys.argv else []
