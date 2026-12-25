from pathlib import Path
path=Path(__file__).with_name('rig6.py')
src=path.read_text()
src=src.replace("exec(compile(base,str(up),'exec'))","")
exec(compile(src,str(path),'exec'))
inject('world=sc.world=',"assert a.edition==8\nexec(compile((here/'glazing.py').read_text(),'glazing.py','exec'))")
base=base.replace('edition=a.edition,',"edition=a.edition,glass_variant='tinted-rear-steering',")
exec(compile(base,str(up),'exec'))
