exec(open('.runtime/cascade/test-rails.py').read().split('for factor in')[0])
for y in [.008,.012,.017,.021,.025,.03,.035,.04,.045,.05]:
 p.CRUSH_LAW['outer']['yield']=y
 p.CRUSH_LAW['inner']['yield']=y*1.12
 d,_=p.run()
 summ=p.summarize(d)
 counter=p.summarize(p.run(extras=tuple(item for item in p.EXTRAS if item.name!='a1'))[0])
 print(y,'cm',[round(e[k]*100) for e in d['residual_crush_m'].values() for k in ['bow','aft']],'peak x',round(max(abs(q[0]) for row in d['stream'] for q in row.values()),2),'events',summ['extra_vehicle_impacts'],counter['extra_vehicle_impacts'],'delta',round(1-counter['total_extra_impulse_ns']/summ['total_extra_impulse_ns'],3),'band',max(round(e['depth'],2) for e in d['events']), 'speed',max(round(np.linalg.norm(q[7:10])) for row in d['stream'][510:] for q in row.values()),flush=True)
