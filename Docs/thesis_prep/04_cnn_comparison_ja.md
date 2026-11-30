# 似た先行研究の CNN と、自分の CNN の比べ方（2026-11-29、Rekha のフィードバック (a)）

*目的：「自分の CNN は何か」「似た研究は何を使っていたか」「なぜ自分はこれを選んだか」を、自分の言葉で説明できるようにする。表の数字・設計は、論文の本文（PDF）を読んで確かめたもの。確かめられなかったものは「未確認」と書いた。*

---

## 1. 自分の CNN（今の本番）

- **自作の小さな CNN**（事前学習なし、一から学習）。`Learning/wm_encoder_study.py` の `SSImgEnc`
- 畳み込み 5 層（3×3）。128×128 → 32×32 に縮める。正規化は GroupNorm、活性化は SiLU
- **位置を残す工夫が 2 つ**
  - CoordConv：入力に「各画素の x, y 座標」を 2 チャンネル足す（Liu et al. 2018）
  - spatial softmax：最後に、特徴マップごとに「どこで一番反応したか (x, y)」と平均を取る（Levine et al. 2016 の方法）
- 出力：128 次元のベクトル
- **シーンの画像と、腕の動きの画像を、別々の CNN で読んで、最後にベクトルをつなげる**（late fusion）

---

## 2. 似た先行研究の CNN（論文で確かめたもの）

| 研究 | 何を学習するか | 画像を読む CNN | 位置を残す工夫 | 動き（action）をどこで入れるか | 事前学習 |
|---|---|---|---|---|---|
| **Levine et al. 2016**（JMLR）End-to-End Visuomotor Policies | 画像 → ロボットのトルク（方策） | 畳み込み **3 層**、全体で約 9.2 万パラメータ | **spatial softmax**（自分と同じ）。プーリングは使わない | ロボットの状態（関節角など）を、画像の特徴点（x, y）と**つなげてから**全結合 2 層 | 1 層目だけ ImageNet の重みで初期化 |
| **Agrawal et al. 2016**（NeurIPS）Learning to Poke by Poking | つつく前後の画像 → つつき方（逆モデル）、前の画像＋つつき → 後の特徴（順モデル） | **AlexNet の最初の 5 層**と同じ形の CNN（シャム型：前後の画像を同じ CNN で読む） | なし（ふつうの CNN） | つつき（位置・角度・長さのベクトル）を、画像の特徴と**つなげてから**全結合 | 未確認 |
| **Finn et al. 2016**（NeurIPS）Video Prediction for Physical Interaction | 今の画像＋動き → 次の画像（動画予測） | **ConvLSTM を積み重ねたもの**（エンコーダ・デコーダ型） | 画素の動きそのものを予測する（DNA / CDNA / STP） | 動きとロボットの状態のベクトルを、**特徴マップ全体に並べて（タイル）、一番小さい特徴マップのチャンネルにつなげる**（途中で合わせる） | なし |
| **Khansari et al. 2020**（ICRA）Action Image | 画像＋つかみ方 → つかめる確率 | 畳み込みまたは ResNet の層（名前の付いた既製品ではない）。入力 256×256 | **動きを、観測と同じカメラの画像として描く**（Action Image） | 観測の画像と動きの画像を**別々の塔**で読み、**32×32 の特徴マップのまま合わせて**から、後ろの塔で判断（途中で合わせる） | 未確認 |
| **Zeng et al. 2020**（CoRL）Transporter Networks | 上から見た画像 → つかむ所・置く所 | **43 層の ResNet**（砂時計型のエンコーダ・デコーダ、完全畳み込み） | 出力も画素ごと（画像と同じ形）。プーリングで潰さない | 動きは「画像のどの画素か」として出力する（画素とそろえる） | なし |
| **Ganapathi et al. 2022**（ICRA）Implicit Kinematic Policies | 画像＋動き → エネルギー（暗黙の方策） | **26 層の畳み込み ResNet**（Florence et al. 2021 の Implicit BC と同じ） | 未確認 | 関節角と手先の姿勢を、画像の特徴と**最後に合わせる**（late fusion）→ 20 層の全結合 ResNet | 未確認 |

### 表から分かること
1. **CNN の大きさ**：小さい（Levine：3 層）から大きい（Transporter：43 層、Ganapathi：26 層）まである。自分の 5 層は、**Levine に近い小さい側**。
2. **位置を残す工夫**：Levine（spatial softmax）、Transporter・Khansari（画素の形のまま扱う）。**位置が大事なタスクでは、ふつうの平均プーリングを避けるのが共通**。自分もこの流れ（spatial softmax）に入る。
3. **動きを入れる場所**（ここが一番大事）

| 入れる場所 | 研究 | 自分 |
|---|---|---|
| 最後に、ベクトルどうしをつなげる（late fusion） | Levine、Agrawal、Ganapathi | **今の本番（数値も画像も）** |
| 途中で、特徴マップの形のまま合わせる（mid fusion） | **Finn、Khansari** | まだ試していない |
| 最初に、入力の画像と重ねる（early fusion） | （Transporter は画素とそろえる点で近い） | 追加実験（0.603 → 0.687） |

4. **動きを画像で表して勝った研究（Khansari）は、画像を「特徴マップのまま」合わせている**。自分の本番は、画像をベクトルに潰してから合わせている。ここが一番大きな違い。

### 前の説明の訂正
- 以前のメモ（`Docs/analysis_20261111/image_diagnosis_and_related_work.md`）では、Khansari を「観測と同じ CNN に重ねて読む（early fusion）」と書いていた。**本文を読むと、実際は別々の塔で読んで、32×32 の特徴マップの段階で合わせる（mid fusion）**。入力で重ねてはいない。説明のときは、この新しい方を使う。

---

## 3. 自分の CNN を選んだ理由（説明できるようにする）

1. **位置が大事なタスクだから**：腕・箱・円柱の位置で結果が決まる。Levine と同じく spatial softmax で位置を残した
2. **データが多くないから**：Task 1 の学習データは 358 シーンペア。43 層の ResNet のような大きいモデルは、過学習しやすい。Levine も、少ないデータのために小さい CNN にしている
3. **4 つのモデルの条件をそろえるため**：数値と画像で、パラメータ数をほぼ同じにした（本番の SS の構成で、画像 187 万、数値 170〜172 万。`results_main_v1v2_ckpt/all_runs.json`）
4. **時間方向のまとめ方は、4 種類を比べたうえで CNN に統一した**：base（今の CNN）、attention、GRU、Transformer を、同じルール（val の損失）で比べた。数値側では GRU が選ばれたが、Rekha の指示（全部 CNN で、先行研究に寄せる）で、数値も画像も base に統一した（protocol 追記 3）

## 4. 自分の CNN の弱点（先行研究と比べて分かること）

- **画像を最後にベクトルで合わせている**ので、「腕のこの画素と円柱のこの画素の奥行きを比べる」ことが苦手。動きを画像で表して勝った研究（Khansari、Finn）は、**特徴マップの形のまま合わせている**
- これは、6 枚目のスライドの結論（「今のモデルの作りは奥行きを比べるのが下手」）を、先行研究の側から裏付ける

---

## 5. (b) で試す作り（先行研究に対応させる）

| | 作り | 対応する先行研究 | 何が分かるか |
|---|---|---|---|
| ① | 今の本番（late fusion、spatial softmax） | Levine | 基準 |
| ② | **mid fusion**：シーンと腕を別々の CNN で読み、32×32 の特徴マップのまま合わせてから、spatial softmax | **Khansari、Finn** | 「特徴マップのまま合わせる」と良くなるか |
| ③ | early fusion（入力で重ねる）、**ゴールの絵なし** | Transporter（画素をそろえる） | 前の追加実験の改善が、「重ねたこと」によるものか（レビューで指摘された対照実験） |
| ④ | ②または③ ＋ **深い CNN（ResNet-18 程度）** | Transporter、Ganapathi | CNN の深さが効くか |

- 評価：Task 1、腕全体・画像、5 seed。val と H5 セットで、H5 の balanced accuracy と衝突の AUPRC。**test は使わない**
- 本番の判定（H1〜H5）は変えない。補足の実験として報告する

---

## 出典（本文で確かめたページ）

- Levine, Finn, Darrell, Abbeel 2016, End-to-End Training of Deep Visuomotor Policies, JMLR — §5.1（pp. 13–14）：畳み込み 3 層、spatial softmax、約 9.2 万パラメータ、状態を特徴点とつなげて全結合 2 層。p. 15：1 層目を ImageNet の重みで初期化。[arXiv:1504.00702](https://arxiv.org/abs/1504.00702)
- Agrawal, Nair, Abbeel, Malik, Levine 2016, Learning to Poke by Poking, NeurIPS — §3.1、Fig. 3（p. 4）：AlexNet の最初の 5 層と同じ形、シャム型、動きは特徴とつなげて全結合。[arXiv:1606.07419](https://arxiv.org/abs/1606.07419)
- Finn, Goodfellow, Levine 2016, Unsupervised Learning for Physical Interaction through Video Prediction, NeurIPS — §3.3（p. 5）：ConvLSTM の積み重ね、状態と動きを特徴マップに並べて一番小さい特徴マップにつなげる。[arXiv:1605.07157](https://arxiv.org/abs/1605.07157)
- Khansari, Kappler, Luo, Bingham, Kalakrishnan 2020, Action Image Representation, ICRA — §III-C、Fig. 5・6：別々の塔、32×32×32 で合わせる。ベクトルの比較対象は、全結合のあと 32×32 に並べて合わせる。（本文の HTML 版で確認）[arXiv:2005.06594](https://arxiv.org/abs/2005.06594)
- Zeng et al. 2020, Transporter Networks, CoRL — §3.2（p. 5）：43 層の ResNet、砂時計型、完全畳み込み、上から見た RGB-D。[arXiv:2010.14406](https://arxiv.org/abs/2010.14406)
- Ganapathi et al. 2022, Implicit Kinematic Policies, ICRA — §III-B（p. 3）：late fusion、画像は 26 層の畳み込み ResNet、EBM は 20 層の全結合 ResNet。Table I（p. 5）：Sweeping は手先 79.4% / 関節 44.3% / 両方 85.9%、Flipping は手先 38.6% / 関節 98.4% / 両方 97.5%。[arXiv:2203.01983](https://arxiv.org/abs/2203.01983)
- Liu et al. 2018, An Intriguing Failing of Convolutional Neural Networks and the CoordConv Solution, NeurIPS（CoordConv。今回は本文を確認していない）
