"""Compute disclosed frame and movement comparisons after decode."""
from picture import *
def metrics(file):
    a=np.loadtxt(file)
    assert a.shape[0]==689 and np.isfinite(a).all()
    def group(begin,end):
        samples,hits,total=a[begin:end,:3].sum(0)
        return dict(blocks=int(samples),matching=int(hits),within_four_px=float(hits/samples),mean_px=float(total/samples))
    return dict(all=group(0,689),rollover=group(123,204),roof=group(176,204),settling=group(204,555))
def main():
    old=D.parent/'2026-12-21-parallax/evidence'
    data={'previous':metrics(old/'h3-120-motion.tsv')}
    for label,path in [('H3','raw-120'),('corrected','h3-120')]:
        value=metrics(E/(path+'-motion.tsv'))
        value['edges']=json.loads((E/(path+'-outline.json')).read_text())
        data[label]=value
    for label in ['0.32','0.61','0.86']:
        data['old_trial_'+label]=metrics(E/('test-'+label+'.tsv'))
    keys=['previous','H3','corrected']
    table=['# 运动偏差与接触区域','','逐对比较各自的 120 赫兹物理引导和解码后视频。四分之一分辨率做高通块匹配。保留双方匹配置信度超过 0.84 的运动块，每格对应全尺寸 4 像素，搜索半径 24 像素。三组像素内容与有效样本量不同，不能把差异解释成碰撞物理正确率。只有本轮迁移与本轮校正使用了同一批生成画面。初剪与终剪分别以各自同一时刻的场景渲染为基准。','','| 版本 | 样本数 | 位移差 ≤ 4 像素 | 全段均差 | 侧翻至倒扣均差 | 车顶触地至倒扣均差 |','|---|---:|---:|---:|---:|---:|']
    for k,name in zip(keys,['上轮母片','同刻迁移','本轮交付母片']):
        x=data[k];z=x['all']
        table.append(f"| {name} | {z['blocks']:,} | {z['within_four_px']:.2%} | {z['mean_px']:.3f} px | {x['rollover']['mean_px']:.3f} px | {x['roof']['mean_px']:.3f} px |")
        print(k,z)
    table+=['','## 边界复核','','物体掩膜边缘附近，物理引导的强梯度能否在两个方向各 3 像素内找到方向相差不超过 25 度的对应梯度。相邻的其他边缘可能误匹配。近地带仅表示离地高度较低的可见表面。','','| 区域 | 同刻迁移 | 交付 |','|---|---:|---:|']
    for k,name in zip(data['H3']['edges'],['黄车','蓝车','金库','警车','警车近地带','金库与警车的投影邻接带']):
        table.append(f"| {name} | {data['H3']['edges'][k]['rate']:.2%} | {data['corrected']['edges'][k]['rate']:.2%} |")
    table+=['','[原始边缘记录](raw-120-outline.jpg) · [校正后边缘记录](h3-120-outline.jpg) · [逐段数值](motion.json) · [同刻迁移](transfer.tsv)']
    (E/'motion.json').write_text(json.dumps(data,indent=1)+'\n')
    (E/'motion.md').write_text('\n'.join(table)+'\n')
if __name__=='__main__':main()
