from pathlib import Path
import csv
D=Path(__file__).resolve().parent
with (D/'lines.tsv').open() as f,(D/'dispatch.tsv').open('w') as out:
    r=csv.DictReader(f,delimiter='\t')
    w=csv.DictWriter(out,r.fieldnames,delimiter='\t',quoting=csv.QUOTE_ALL,lineterminator='\n')
    w.writeheader()
    for row in r:
        if row['role']!='dispatch':continue
        row['speaker']='Ryan'
        row['direction']='冷静的普通话，男低音，语气干脆沉稳，声音不大。熟练而快速地通报目标，句尾压低，语速快，制止喊叫。'
        if row['id']=='r04':row['spoken']='发现目标。两辆皮卡，后面拖着金库。'
        if row['id']=='r20':row['spoken']='封住路口。'
        w.writerow(row)
