"""Drive the existing six cameras from a wheel equilibrium solution, in an isolated run tree."""
from pathlib import Path
import os,json
home11=Path(__file__).resolve().parent
path=home11/'rig6.py'
wrapper=path.read_text()
assert wrapper.count("exec(compile(base,str(up),'exec'))")==1
exec(compile(wrapper.replace("exec(compile(base,str(up),'exec'))",""),str(path),'exec'))
params11={'mass_kg':1641.1,'front_fraction':.43,'front_kpa':float(os.getenv('FRONT_KPA','240')),'rear_kpa':float(os.getenv('REAR_KPA','240'))}
mode11=os.getenv('BRAID_VARIANT','pressure')
def once11(old,new):
    global base
    if base.count(old)!=1: raise ValueError(old)
    base=base.replace(old,new)
legacy11=mode11 in ('pressure','rear')
exec(compile((home11/'assembly.py').read_text(),'assembly.py','exec'))
once11("(here/'contact-load.py').read_text()", "contact_source(here/'contact-load.py',legacy11)")
once11('compression=apply_static_load(.011,.013)',"""tire11={'__name__':'load_model'}
    exec(compile((here/'load.py').read_text(),'load.py','exec'),tire11)
    state11=tire11['solve'](**params11)
    fd11,rd11=state11['front_drop_m'],state11['rear_drop_m']
    drop11=.5*(fd11+rd11)
    assert 0<min(fd11,rd11) and max(fd11,rd11)<.025
    compression=apply_static_load(fd11,rd11)
    (dest/'pressure.json').write_text(json.dumps(state11,indent=1))
    print('STATIC equilibrium',fd11,rd11,flush=True)""")
once11("(here/'trim.py').read_text()", "(here/'trim.py').read_text().replace('-.012','-drop11')")
once11("(here/'materials.py').read_text()", """(here/'materials.py').read_text().replace('.329,.340','.340-fd11,.340').replace('.344,.357','.357-rd11,.357')""")
inject('world=sc.world=',"""assert a.edition==8
audit_axles(legacy11)
exec(compile((here/'glazing.py').read_text(),'glazing.py','exec'))
for filename11 in stages11:
    exec(compile((here/filename11).read_text(),filename11,'exec'))""")
if mode11 in ('dense','detail','leather','mould'):
    exec(compile((home11/'tread.py').read_text(),'tread.py','exec'))
    finish_source="Path(__file__).with_name('finish.py').read_text()"
    once11(finish_source,"refined("+finish_source+")")
stages11={'mould':['rear.py','cabin-detail.py','transmission.py','finish11.py','seat-tone.py','emboss.py'],'leather':['rear.py','cabin-detail.py','transmission.py','finish11.py','seat-tone.py'],'dense':[],'detail':['rear.py','cabin-detail.py','transmission.py','finish11.py'],'inside':['rear.py','cabin-detail.py','transmission.py'],'fixed':[],'tail':['rear.py'],'pressure':[],'rear':['rear.py'],'interior':['cabin-detail.py','transmission.py'],'coat':['finish11.py'],'joint':['rear.py','cabin-detail.py','transmission.py','finish11.py']}[mode11]
once11('edition=a.edition,','edition=a.edition,variant=mode11,applied=stages11,loads=params11,drops_m=[fd11,rd11],')
if mode11 in ('joint','inside','detail','leather','mould'):
    once11('sc.cycles.seed=42','sc.cycles.seed=42;sc.cycles.min_transparent_bounces=8')
exec(compile(base,str(up),'exec'))
