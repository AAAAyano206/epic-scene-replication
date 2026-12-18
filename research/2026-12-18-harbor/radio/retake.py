"""Reduce the pitch range on the radio reports. Keep the three cast identities."""
from pathlib import Path
import csv
d=Path(__file__).resolve().parent
with (d/'lines.tsv').open() as src,(d/'second.tsv').open('w') as out:
    rows=csv.DictReader(src,delimiter='\t')
    writer=csv.DictWriter(out,rows.fieldnames,delimiter='\t',quoting=csv.QUOTE_ALL,lineterminator='\n')
    writer.writeheader()
    for r in rows:
        if int(r['id'][1:]) not in [3,4,5,6,9,13,15,17,20,21]:continue
        r['direction']='近距离耳麦，电影现场低声说话。音量小，压低声音，口型小，低音区，语调极窄。普通话，像向旁边的同伴说话，简洁、成熟、略带喘息。不要表演感。'
        if r['role']=='dispatch':r['direction']='职业警官对着胸麦平静地传递消息。迅速连贯，简短低声，字间不停顿，不拖腔。很轻的普通话男声，没有播音腔。'
        if r['id']=='r21':r['direction']='轻声耳语，带着疲惫，男中音极轻地呼出三个字，压着气息、很平、很低。'
        writer.writerow(r)
