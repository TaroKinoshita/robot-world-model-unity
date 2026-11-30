# 必須の論文 2 本の比較（2026-11-30、フェーズ 2「1 本の論文を深く読む」の準備）

*Ganapathi et al. 2022（IKP）と Khansari et al. 2020（Action Image）の 2 本を、PDF で最初から最後まで読んで比べた。数字は本文の表から取った。*

**結論：必須の 1 本は Ganapathi（研究の芯と H1・H2・H4・H5 の元）。2 本目は Khansari（H3 の元。モデルの形が一番近い）。**

---

## 1. 比較表

| | **Ganapathi et al. 2022（IKP）** | **Khansari et al. 2020（Action Image）** |
|---|---|---|
| 問い | 動きを**手先の座標（Cartesian）で表すか、関節で表すか**。両方入れたらどうなるか | 動きを**画像で表すか、ベクトルで表すか** |
| 自分の仮説との対応 | H1・H2・H4・H5（手先か腕全体か） | H3（数値か画像か） |
| モデル | 方策（implicit BC）。観測と動きを入れて、エネルギーを出す | **評価器（critic）**。観測と動きを入れて、**成功確率を出す** |
| 動きの入れ方 | 数字だけ。画像の特徴と**最後につなげる**（late fusion）。画像は 26 層の ResNet、EBM は 20 層の全結合 ResNet（§III-B） | 腕の 3 点を画像に描く。シーンと**別々の塔で 32×32×32 まで読んで重ねる**（mid fusion）（§III-C、Fig. 5・6） |
| 比べ方 | 作りを同じにして、表し方だけを替える | 同じ。比べる相手は「同じ作りで、動きをベクトルで入れたもの」 |
| 主な結果 | Table I（3 seed）。Sweeping：手先 79.4 ／ 関節 44.3 ／ 両方 **85.9**。Flipping：手先 38.6 ／ 関節 **98.4** ／ 両方 97.5 | Table II（シミュレーション、Dataset C）：画像 85.5〜89.3% ／ ベクトル 69.1%。Table III（実機、2,160 回）：画像 80.6〜84.4% ／ ベクトル 53.4% |
| データ | 1 タスクに 1,000 本のデモ（§V-A） | **720 万回**のつかみ（Table I） |
| ロボット | KUKA 2 台（シミュレーション）、**UR5e**（§V-B・C） | 移動マニピュレータ 8 台 |

## 2. 読んで分かった、自分の研究に直接効くこと

### Ganapathi
- **腕全体の表し方が、自分とほぼ同じ。** IKP は関節角に加えて、**腕の各リンクの 6 次元の位置と向き**も入れる（§IV-B）。自分の腕全体・数値（関節 6 ＋ 9 点の位置と回転 = 69 次元）は、この考え方と同じ。
- **H2 の根拠になる文がある。** Flipping（肘で箱を持ち上げる）では手先が 38.6% まで落ちる。著者はこれを、腕全体で物に触れる（whole-body）タスクでは関節の表し方が合うから、と説明している（§V-A）。これは「腕全体が当たるかは、手先だけでは分からない」という H2・H5 の考え方そのもの。
- **限界**：方策の研究で、結果を予想する研究ではない。画像で表すことは試していない。seed は 3 つ。実機は定性的な結果だけ（§V-C）。

### Khansari
- **モデルの形は、こちらの方が自分に近い。** 「観測と動きを入れて、結果（成功するか）を出す」評価器は、自分の world model（観測と計画した動きを入れて、当たるか・届くかを出す）と同じ形。
- **比べる相手のベクトル版は、ただの late fusion ではない**（§III-C）。ベクトルを全結合（256 → 32）に通し、32×32 に並べて重ねている。なので Khansari の比較は「mid fusion の画像 対 mid fusion のベクトル」で、自分の「late fusion の画像 対 late fusion の数値」とは条件が違う。
- **データの量の差が大きい。** Khansari は 720 万回、自分は 358 シーンペア。ただし Table II では、データが少ないとき（Dataset A、270 万回）ほど画像の勝ち方が大きい（RGB 79.1% 対 ベクトル 20.5%）。なので「データが少ないから画像が負けた」とは単純には言えない。**画像が負けたことを説明するときの、一番の論点**になる。
- 描いているのは手先の 3 点だけで、腕全体は描いていない。つかむ所のまわりを 128×128 に切り出している（§III-B）。

## 3. 前のメモとの関係

- `04_cnn_comparison_ja.md` に書いた要約と、食い違いはなかった。
- 今回新しく確かめたのは、データの量、Khansari のベクトル版の作り、IKP がリンクごとの位置と向きを入れていること、の 3 つ。

## 出典

- Ganapathi, Florence, Varley, Burns, Goldberg, Zeng (2022). *Implicit Kinematic Policies: Unifying Joint and Cartesian Action Spaces in End-to-End Robot Learning.* ICRA. [arXiv:2203.01983](https://arxiv.org/abs/2203.01983)。§III-B、§IV-A・B、§V-A〜C、Table I・II
- Khansari, Kappler, Luo, Bingham, Kalakrishnan (2020). *Action Image Representation: Learning Scalable Deep Grasping Policies with Zero Real World Data.* ICRA. [arXiv:2005.06594](https://arxiv.org/abs/2005.06594)。§III-B・C、Fig. 5・6、Table I〜III
