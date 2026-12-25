# 复跑说明

所有路径相对本实验的一个私有工作副本。不要把 source、data、panos、work、原图和外部权重提交。输出目录先留空，单卡串行或按下列相互独立的命令分配不同空闲卡。同一输出名只写一次。生成引擎为 PyTorch + Triton 的实车静态外观场，无视频生成模型。图像处于显示色域，光照近似不是线性光物理材质反演。

## 输入

在 [GSA 的公开研究数据包](https://github.com/BGU-CS-VIL/GSA#2-data--pre-trained-models) 中取 real_car 的 2024_04_23_15_41_09，按原始条款使用。将 data 下 images 的 JPG、sparse/0 的 cameras.bin 与 images.bin、对应 models 的 point_cloud/iteration_7000/point_cloud.ply 放入同一 source 目录。照片列表及哈希见 [split](log/split.json)。相机文件的 SHA-256 依次为 `58abcee426cb067759c629447a7fe2cde8b64caa924e5503b35650726227fb78` 与 `dede8c44faa9f5727d145f62b7121b3abfce56ad73a057dfe3bb401558a67e96`。点云字段布局限这个序列。高阶球谐系数乘 300 压缩为 int8，位置为 float32，其他关键字段用 float16 保存，光栅时转回 float32。

将 Poly Haven 的 [阴天机库](https://polyhaven.com/a/hanger_exterior_cloudy) 8K、[停车场](https://polyhaven.com/a/mall_parking_lot) 4K 与 8K、[外滩夜景](https://polyhaven.com/a/shanghai_bund) 4K 放在 panos 目录，依次重命名为 sky.hdr、mall_parking_lot.hdr、mall8.hdr 与 shanghai_bund.hdr。哈希依次如下。

```text
a23cbaa03a1407b008918fd6edcd2be55cc7f3ba8fc9f930eed0ed677b1fae45
40397d614da627423de75eff73bbd32a8cc4dd6751c253f59b8df0e5f191fae1
fafa6f7d57cb5f95538afb1dab9b10d4c8715476d1a71fd72602e30f72e3c36c
2e72825fd2502ae649f59035ecc9887c7d217dfe1a32e7915146d587fa2816e3
```

## 执行

CPU 预处理依赖 NumPy 和带 SIFT 的 OpenCV。GPU 端依赖 NVIDIA RTX 5090、PyTorch 2.14.1+cu130、Triton、NumPy、Pillow。训练的浮点原子加法顺序可能导致微小数值差异。两台主机实跑时复制同一份私有 data 和 code，按任务分别回收 work。以下为等价的单工作目录顺序。

```sh
mkdir -p work data
python3 code/prepare.py
python3 code/photos.py
python3 code/environments.py
python3 code/probe.py
python3 code/kinematics.py --self-test
python3 code/render.py r27
python3 code/render.py r28
for seed in 0 277 278 279
do
    python3 code/learn.py "$seed" 720
done
python3 code/pair.py
python3 code/align.py
for seed in 0 277 278 279
do
    python3 code/learn.py "$seed" 720 corrected
done
cp -R work/retrained work/r30
python3 code/rebuild.py shell cloud plain no-tyres
python3 code/rebuild.py tread cloud plain
python3 code/rebuild.py r31 cloud relight
python3 code/rebuild.py sun sun relight
python3 code/rebuild.py dusk dusk relight
python3 code/physical.py fixed cloud
python3 code/physical.py fixedsun sun
python3 code/physical.py fixeddusk dusk
python3 code/finish.py finalcloud cloud
python3 code/finish.py finalsun sun
python3 code/finish.py finaldusk dusk
python3 code/finish.py r32 mall
python3 code/finish.py extra mall spare
python3 code/adjoint.py 277 4 delta
python3 code/adjoint.py 278 4 delta278
python3 code/adjoint.py 279 4 delta279
python3 code/consensus.py
python3 code/pack.py work r27 r28 r29 mix277 mix278 mix279 r30 shell tread r31 sun dusk fixed fixedsun fixeddusk finalcloud finalsun finaldusk r32 extra residual consensus
python3 code/compare.py
```

程序中的 0 只跑评估。retrained 的文件作为 R30 的原图，在发布索引把该组 round 名改成 r30。refit277、278、279 各六张自动回退，与 R28 逐字节相同。原始输入不公开再分发。pair 与 diagnose 只在私有空间使用，无需把源机位图拷进交付。检查集重复用于研究诊断，对上游模型和整个研究流程均不构成独立泛化证明。新车型和实车独立新拍待验证。
