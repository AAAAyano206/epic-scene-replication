"""Compile the locked five-minute screenplay and independently inspect shot boundaries."""
from pathlib import Path
import json, re
from collections import Counter
D=Path(__file__).resolve().parent
roles={'R':'红车','B':'蓝车','Y':'黄车','G':'灰车','A':'白条','D':'双灯'}
def tc(s): return f'{s//60:02d}:{s%60:02d}'
def parse():
    shots=[]; t=0
    for l in (D/'script.txt').read_text().splitlines():
        if not l:continue
        if l.startswith('# '): act=l[2:];continue
        d,title,v,old,method,action,camera,sound,cut=l.split('|')
        shots.append(dict(n=len(shots)+1,start=t,end=t+int(d),act=act,title=title,visible=v.replace('—',''),
                          old=list(map(int,old.split(','))),method=method,action=action,camera=camera,sound=sound,cut=cut))
        t+=int(d)
    assert len(shots)==75 and t==300
    return shots
def dump(s,name='shots.json'):(D/name).write_text(json.dumps(s,ensure_ascii=False,indent=2)+'\n')
def positions(rows):
    keys={}
    for line in (D/'blocking.txt').read_text().splitlines():
        if not line or line.startswith('#'):continue
        tag,*fields=line.split()
        updates=dict(f.split(':',1) for f in fields)
        assert set(updates)<=set('RBYGADC') and int(tag) not in keys
        keys[int(tag)]=updates
    state=keys[0].copy(); prev=state.pop('C')
    for r in rows:
        n=r['n']; changes=keys.get(n,{}).copy()
        r['before']=state.copy();r['prop']=changes.pop('C',prev)
        state.update(changes)
        r['after']=state.copy();prev=r['prop']
    return rows
def check(rows):
    assert sum(t['end']-t['start'] for t in rows)==300
    assert len({t['act'] for t in rows})==7
    assert len(rows)==75 and rows[0]['start']==0 and rows[-1]['end']==300
    for i,r in enumerate(rows):
        assert r['n']==i+1 and r['start']<r['end']
        assert set(r['visible'])<=set(roles)
        assert set(r['before'])==set(r['after'])==set(roles)
        if i:
            assert rows[i-1]['end']==r['start'] and rows[i-1]['after']==r['before']
        for x in r['old']:assert (D/f'evidence/{x:02}.jpg').is_file()
        for c in roles:
            if '退出' in r['before'][c]:
                assert c not in r['visible'] and r['after'][c]==r['before'][c]
        if 5<=i+1<68: assert '红车读卡器' in r['prop']
        if 70<=i+1: assert '记者' in r['prop']
    for n,target in {8:'AD',14:'YRBAD',18:'RA',19:'YRABD',20:'YRA',27:'BD',28:'BD',29:'D',43:'RG',44:'RG',45:'BYARG',47:'YBA',49:'BA',50:'A',51:'A',52:'YBA',56:'RBYG',59:'RBYG',60:'BYG',61:'RBYG',62:'RBYG',67:'RBY'}.items():
        assert set(rows[n-1]['visible'])==set(target),(n,target)
    for c,exit_at in [('D',29),('A',52),('G',63)]:
        assert next(s['n'] for s in rows if s['after'][c].startswith('退出'))==exit_at
    for n,c,txt in [(18,'A','净超红'),(19,'A','橙牌外环'),(22,'D','跟蓝'),(24,'G','并进红后'),(42,'R','擦墙'),(43,'R','反超'),(49,'B','清过'),(61,'G','尚未转向'),(62,'G','净空后')]:
        assert txt in rows[n-1]['after'][c]
    return dict(shots=len(rows),acts=7,boundaries=len(rows)-1,vehicle_state_pairs=6*(len(rows)-1),seconds=300,frames=7200,method=dict(Counter(r['method'] for r in rows)),lines=sum(len(re.findall('(红|蓝|黄|灰|父|记者)「([^」]+)」',r['sound'])) for r in rows),exit_shots={'D':29,'A':52,'G':63})
def assemble(rows):
    sheet=['# 《潮汐线》第二稿 · 逐镜拍摄台本','',
           '[分镜浏览器](board.html)　·　[故事与剧本](story.md)　·　[导演阐述](director.md)　·　[上一版审计](audit.md)　·　[逐镜状态数据](shots.json)','',
           '每秒 24 帧。时间为片内分秒，切出时码不含该帧。镜头焦距按全画幅等效给出。切前和切后记录同一条现实时间线，闪回期间车辆仍在原路行驶。「画内」包括该车的驾驶位和局部。蓝、红、黄为三位车手，灰为前车队经理，黑甲有白条，黑乙有双琥珀灯。旧镜号是定剪编号，链接到原版首帧、中帧和末帧。它只说明改动依据。','',
           '「补拍」需新的主体动作或空间关系。「改剪」从旧素材中择段，有些还要求局部接拍、合成或调色。若对不上相位和轴线，转为补拍。所有镜头均为拍摄方案。','']
    act=''
    for r in rows:
        n=r['n']
        if act!=r['act']:
            act=r['act']; sheet += ['## '+act,'']
        visible='、'.join(roles[k] for k in r['visible']) or '不以在场车辆为主体'
        old='、'.join(f'[{v:02}](evidence/{v:02}.jpg)' for v in r['old'])
        sheet.extend([f"### {n:02}　{tc(r['start'])}–{tc(r['end'])}　{r['title']}",'',
                    f"**{r['method']}**　{r['end']-r['start']} 秒　·　{(r['end']-r['start'])*24} 帧　·　画内 {visible}　·　对照旧镜 {old}",'',
                    r['action'],'',f"**摄影与表演**　{r['camera']}",'',f"**声音**　{r['sound']}",'',f"**切口**　{r['cut']}",'',f"**证物**　{r['prop']}",'',
                    '| 车辆 | 在画 | 切入 | 切出 |','| --- | --- | --- | --- |'])
        for k,v in roles.items():
            sheet.append(f"| {v} | {'是' if k in r['visible'] else '否'} | {r['before'][k]} | {r['after'][k]} |")
        sheet.append('')
    (D/'storyboard.md').write_text('\n'.join(sheet).strip()+'\n')
if __name__=='__main__':
    s=positions(parse()); stats=check(s)
    dump(s); dump(stats,'validation.json'); assemble(s);print(stats)
