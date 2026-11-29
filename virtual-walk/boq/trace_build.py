# Runs design/tools/build_model.py unchanged and logs every call of its item builders (guard, fascia, downlight, desk, chair,
# counter, column, spiral ...) with arguments, so quantities come from the same code that builds the model. Output: trace.json
import sys,os,json,runpy,numpy as np
HERE=os.path.dirname(os.path.abspath(__file__)); TOOLS=os.path.join(HERE,'..','design','tools'); SRC=os.path.join(TOOLS,'build_model.py')
os.environ.setdefault('SRC',os.path.join(HERE,'..','design','base')); os.environ.setdefault('OUT','/tmp/boq_chk')
WANT={'guard','edge_guard','fascia','downlight','desk','chair','counter','column','spiral2','run','box','bar','hexa','put'}
LOG=[]
def clean(v):
    if isinstance(v,np.ndarray): return np.round(v,4).tolist() if v.size<=12 else f'array{v.shape}'
    if isinstance(v,(float,np.floating)): return round(float(v),4)
    if isinstance(v,(int,np.integer,str,bool)) or v is None: return v
    if isinstance(v,(list,tuple)): return [clean(x) for x in v][:12]
    return str(type(v).__name__)
def prof(frame,event,arg):
    if event!='call': return
    co=frame.f_code
    if co.co_filename!=SRC or co.co_name not in WANT: return
    back=frame.f_back; caller=back.f_code.co_name if back and back.f_code.co_filename==SRC else '?'
    LOG.append(dict(fn=co.co_name,caller=caller,line=back.f_lineno if back else 0,args={k:clean(frame.f_locals[k]) for k in co.co_varnames[:co.co_argcount]}))
sys.path.insert(0,TOOLS); os.chdir(TOOLS); sys.setprofile(prof)
try: runpy.run_path(SRC,run_name='__main__')
finally: sys.setprofile(None)
json.dump(LOG,open(os.path.join(HERE,'trace.json'),'w'))
import collections; print(collections.Counter((l['fn'],l['caller']) for l in LOG).most_common(40))
