'''protocol 追記 15・16 の図：腕全体のモデルの H5 の balanced（H5 評価専用セット）。 py -3.11 Learning/fig_cnn_cmp.py'''
import json, matplotlib
matplotlib.use('Agg'); import matplotlib.pyplot as plt
from pathlib import Path
plt.rcParams['font.family']='Yu Gothic'
D=Path(r'C:\UnityProjects\PerceptionTestHDRP\Docs\encoder_fix\results_cnn_cmp')
r=json.loads((D/'compare.json').read_text(encoding='utf-8'))['h5']
import numpy as np
rows=[('① 自作CNN（late）','① 本番（自作 5 層、late）','#9aa5b1'),('② ResNet-18（late）','② ResNet-18（late）','#9aa5b1'),
('④ early fusion','④ early fusion（ゴールの絵なし）','#9aa5b1'),('③ mid fusion','③ mid fusion','#2f6fb3'),
('数値・本番（late）','（参考）数値・本番','#d9a441'),('⑥ 数値・ResNet-18','⑥ 数値・シーンだけ ResNet-18','#d9a441'),('⑦ 数値・mid（敷きつめ）','⑦ 数値・mid（敷きつめ、追記 16）','#d9a441')]
fig,ax=plt.subplots(figsize=(8,4.2))
for i,(lab,k,c) in enumerate(rows):
    s=np.array(r[k]['per_seed_bal']); m=r[k]['bal']
    ax.barh(i,m,color=c); ax.scatter(s,[i]*5,s=12,color='k',zorder=3); ax.text(0.99,i,f'{m:.3f}',va='center',ha='right',fontsize=10,fontweight='bold')
ax.axvline(0.5,color='gray',ls='--',lw=1); ax.text(0.505,len(rows)-0.4,'あてずっぽう 0.5',fontsize=8,color='gray')
ax.set_yticks(range(len(rows))); ax.set_yticklabels([x[0] for x in rows]); ax.invert_yaxis(); ax.set_xlim(0.45,1.0)
ax.set_xlabel('H5 の balanced（H5 評価専用セット、5 seed の平均。点 = seed ごと）')
ax.set_title('腕全体のモデル：作りごとの H5（青・灰 = 画像、黄 = 数値）',fontsize=11)
fig.tight_layout(); fig.savefig(D/'fig_h5_balanced.png',dpi=150)
