"""Run a SPICE netlist through KiCad's bundled libngspice; print or save vectors."""
import ctypes, sys, os
LIB="/Applications/KiCad/KiCad.app/Contents/PlugIns/sim/libngspice.0.dylib"
ng=ctypes.CDLL(LIB)
out=[]
CB_S=ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_void_p)
CB_E=ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_int, ctypes.c_bool, ctypes.c_bool, ctypes.c_int, ctypes.c_void_p)
def _s(m,i,p):
    out.append(m.decode(errors='replace')); return 0
def _e(a,b,c,d,p): return 0
s=CB_S(_s); e=CB_E(_e)
ng.ngSpice_Init(s,s,e,None,None,None,None)
def cmd(c):
    return ng.ngSpice_Command(c.encode())
if __name__=="__main__":
    net=sys.argv[1]
    cmd("set ngbehavior=ltps")
    cmd("source "+net)
    for c in sys.argv[2:]: cmd(c)
    print("\n".join(out[-int(os.environ.get('TAIL','60')):]))
