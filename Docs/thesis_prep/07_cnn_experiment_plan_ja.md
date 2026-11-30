# CNN の比較実験の計画案（2026-11-30、フェーズ 1 の準備。まだ protocol には書いていない）

*Rekha のフィードバック「Compared to other CNN architecture based on previous similar research」への (b)（実験で比べる）の計画。先行研究で実際に使われている CNN を調べて、どれと比べるかを決めた。この案が OK なら、protocol に追記 15 として書いてコミットしてから学習を始める。*

---

## 1. 似た研究で使われている CNN（調べた結果）

比べる軸は 2 つある：**(A) CNN の作り（どんな CNN か）** と **(B) 動きを入れる場所（どこで合わせるか）**。

### (A) CNN の作り

| 型 | 使っている研究 | 中身 | 確かめ方 |
|---|---|---|---|
| **小さい CNN ＋ spatial softmax**（自分と同じ型） | Levine et al. 2016 | 畳み込み 3 層、spatial softmax、約 9.2 万パラメータ | 本文（`04_cnn_comparison_ja.md`） |
| **浅い CNN を一から学習** | Hansen et al. 2023（DrQ-v2 などと同じ形） | 畳み込み 4〜6 層。事前学習済みの ResNet-50 などと同じくらいの成績 | 本文 §2・§4 |
| **world model の標準の CNN** | Hafner et al. 2023（DreamerV3） | stride 2 の畳み込みを重ね、最後は平らに並べる（flatten） | 本文の一部。層の数などは**未確認** |
| **ResNet-18 ＋ spatial softmax ＋ GroupNorm、一から学習** | **Chi et al. 2023（Diffusion Policy）**、Mandlekar et al. 2021（robomimic） | Diffusion Policy は「事前学習なしの普通の ResNet-18」を使い、平均プーリングを spatial softmax に、BatchNorm を GroupNorm に替えた（§3.2） | Diffusion Policy は本文 §3.2。robomimic の「ResNet-18 ＋ spatial softmax」は付録の要約からで**未確認** |
| **深い ResNet** | Zeng et al. 2020（Transporter、43 層）、Ganapathi et al. 2022（26 層） | 大きい CNN | 本文（`04`） |
| AlexNet 型 | Agrawal et al. 2016 | AlexNet の最初の 5 層と同じ形 | 本文（`04`） |

**大事な発見**
- 今のロボットの画像学習で一番よく使われているのは、**ResNet-18 を一から学習し、spatial softmax と GroupNorm に替えたもの**（Diffusion Policy）。これは**自分の CNN（GroupNorm ＋ spatial softmax）を深くしたもの**にあたるので、比べる相手としてちょうどよい
- **反対の結果もある**：robomimic は、ResNet を浅い CNN に替えると成績が 25〜62% 落ちたと報告し、「大きい画像エンコーダが大事」と書いている（§4.4）。一方 Hansen et al. 2023 は、浅い CNN でも十分と報告している。**どちらが自分のタスクに当てはまるかは、実験しないと分からない** → これが比べる理由になる

### (B) 動きを入れる場所

| 入れる場所 | 研究 | 自分 |
|---|---|---|
| 最後にベクトルをつなげる（late fusion） | Levine 2016、Agrawal 2016、Ganapathi 2022 | 今の本番 |
| 途中で、特徴マップの形のまま合わせる（mid fusion） | Khansari 2020、Finn 2016 | まだ試していない |
| 最初に入力を重ねる（early fusion） | Transporter に近い | 追加実験（ゴールの絵つき）で 0.603 → 0.687 |

---

## 2. 比べる作り（案）

**1 回に 1 か所だけ変える**ようにした。前の案の「④ = ② か ③ ＋ 深い CNN」は 2 か所を同時に変えるので、効いた理由が分けられない。なので、深い CNN は今の late fusion のまま入れる形に変えた。

| | 作り | 変える所 | 対応する先行研究 | 何が分かるか |
|---|---|---|---|---|
| **①** | 今の本番（自作 5 層 ＋ spatial softmax、late fusion） | — | Levine 2016 | 基準（今ある結果を使う。回し直さない） |
| **②** | **ResNet-18 ＋ spatial softmax ＋ GroupNorm**、一から学習、late fusion | CNN の作りだけ（シーンと腕の両方の CNN） | **Diffusion Policy、robomimic**（深さは Transporter・Ganapathi） | 標準の深い CNN にすると良くなるか（「CNN が小さすぎた」のか） |
| **③** | **mid fusion**：シーンと腕を自作 CNN で別々に 32×32 の特徴マップまで読み、重ねてから畳み込み → spatial softmax | 合わせる場所だけ | **Khansari 2020、Finn 2016** | 特徴マップの形のまま合わせると良くなるか |
| **④** | **early fusion、ゴールの絵なし**（シーン 4ch ＋ 腕 50ch を最初から重ねる） | 前の追加実験からゴールの絵を外す | 前の追加実験の対照 | 前の改善が「重ねたこと」によるものか |
| ⑤（時間があれば） | ResNet-18 ＋ mid fusion | ② と ③ の組み合わせ | Khansari ＋ Diffusion Policy | 両方を合わせると足し算になるか |
| ⑥（時間があれば） | 腕全体・**数値**で、シーンの CNN だけ ResNet-18 | 数値モデルのシーンの CNN | — | ② で画像が良くなったとき、数値も同じだけ良くなるか（画像と数値の差が残るか） |

### 入れなかったもの（理由も説明できるように）
- **事前学習済みの重み（ImageNet、R3M など）**：入力が RGB 3ch ではない（シーン 4ch、腕 50ch）ので、そのままでは使えない。画像のモデルだけ外の知識が増えて、数値との比較が不公平になる。Hansen 2023 でも、一から学習で同じくらいだった（`05_why_custom_cnn_ja.md`）
- **DreamerV3 型（最後を flatten）**：自分の CNN との違いが「spatial softmax か flatten か」だけで、浅さはほぼ同じ。この研究の問いにはあまり効かない。時間が余れば足す候補
- **AlexNet 型**：古く、今の研究ではあまり使われない
- **43 層などのもっと深い ResNet**：データ（358 シーンペア）に対して大きすぎる。ResNet-18 で「深くすると変わるか」は見られる

---

## 3. 条件（全部の作りで同じ）

| 項目 | 値 |
|---|---|
| タスク・モデル | Task 1、**腕全体・画像**（⑥ だけ腕全体・数値） |
| データ | `Episodes/_main_v1v2/_cache/wm_128x25.h5`（25 枚の等間隔）、分け方は本番と同じ（train 358・val 77・test 76 シーンペア） |
| 学習 | 本番（`main_ss5`）と同じ：AdamW、lr 3e-4、バッチ 16、最大 40 epoch、cosine、early stopping（patience 8） |
| seed | 0〜4 の 5 つ |
| 出力・損失・まとめの全結合 | 本番と同じ |
| パラメータ数 | ② は本番（187 万）よりずっと大きくなる（ResNet-18 は 1 つで約 1,100 万）。**大きさを変えること自体が比べたいこと**なので、そろえない。全部の作りの数を記録する |

## 4. 評価と判断（結果を見る前に決めておくこと）

- **test は使わない**。val と H5 評価専用セットだけ
- **主な指標**：H5 の balanced accuracy（H5 セット、5 seed の平均。追記 8 と同じ計算）
- **副の指標**：衝突の AUPRC（val、Task B）、位置の誤差（val）、H5 の AUROC、wrist-down 側・wrist-up 側の値
- **判断**：① との差の 95% CI（シーンペア単位の対応ありブートストラップ）が 0 より上なら「良くなった」、下なら「悪くなった」、またぐなら「差は分からない」
- **位置づけ**：探索的な追加実験。本番の判定（H1〜H5）は変えない。どの作りが良くても、本番の結果は差し替えない
- 比べる数が複数あるので、主な指標（②〜④ の 3 つ）には Holm の補正をかけて報告する

## 5. 予定（12/10 で凍結）

| 日 | やること |
|---|---|
| 12/1〜2 | この案を確定 → protocol の追記 15 を書いてコミット |
| 12/2〜3 | ②〜④ を実装。1 epoch だけ回して動くか確かめる。② の 1 回の学習時間を測る |
| 12/3〜6 | ②〜④ × 5 seed を学習（15 回）。待つ間にフェーズ 0 の練習 |
| 12/7〜8 | 評価・表。時間があれば ⑤・⑥ |
| 12/9〜10 | 平易な解説を書いて、実験を凍結 |

- **間に合わないときに削る順番**：⑥ → ⑤ → ④
- 学習時間の見込み：① は 1 回 10〜20 分。② は ResNet-18 なので数倍かかるかもしれない（**未測定**。12/3 に測ってから、⑤・⑥ をやるか決める）

---

## 6. 出典

| 論文 | 使った所 | 確かめ方 |
|---|---|---|
| Chi et al. (2023). *Diffusion Policy: Visuomotor Policy Learning via Action Diffusion.* RSS. [arXiv:2303.04137](https://arxiv.org/abs/2303.04137) | §3.2：事前学習なしの ResNet-18、spatial softmax、GroupNorm | 本文の HTML 版。§5.4 の「事前学習あり・なしの比較」の数字は要約からで**未確認** |
| Mandlekar et al. (2021). *What Matters in Learning from Offline Human Demonstrations for Robot Manipulation.* CoRL. [arXiv:2108.03298](https://arxiv.org/abs/2108.03298) | §4.4：ResNet を浅い CNN にすると 25〜62% 落ちる。§3.2：データは 200〜300 本 | 本文の HTML 版。付録の「ResNet-18 ＋ spatial softmax」は要約からで**未確認** |
| Hafner et al. (2023). *Mastering Diverse Domains through World Models*（DreamerV3）. [arXiv:2301.04104](https://arxiv.org/abs/2301.04104) | 画像は CNN、ベクトルは全結合で読む | 本文の一部。層の数・カーネルなどは**未確認** |
| Hansen et al. (2023). ICML. [arXiv:2212.05749](https://arxiv.org/abs/2212.05749) | 浅い CNN 4〜6 層を一から学習 | `05_why_custom_cnn_ja.md` |
| Levine 2016、Agrawal 2016、Finn 2016、Khansari 2020、Zeng 2020、Ganapathi 2022 | 作り・合わせる場所 | `04_cnn_comparison_ja.md` |
| He et al. (2016). *Deep Residual Learning for Image Recognition.* CVPR | ResNet-18 そのもの | 論文で引く前に確認 |
