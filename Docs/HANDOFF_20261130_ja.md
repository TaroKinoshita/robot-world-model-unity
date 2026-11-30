# 引き継ぎメモ（2026-11-30）：別の Claude セッション向け

*このメモだけ読めば、研究の前提・今の状態・これからやることが分かるように書いた。詳しい中身は「参照」に書いたファイルを読むこと。*

---

## 0. 最初に必ず守ること

1. **学生本人が自分のプロジェクトを説明できることを最優先する。**
   - 2026-11-24 の打ち合わせで、指導教員（Rekha）から：生成 AI の使用は全面 OK。ただし**自分のプロジェクトを自分で説明できなければ評価は 0**。プロジェクトから学ぶことを一番求めている
   - CNN のアーキテクチャを聞かれて即答できず、問題だと指摘された
   - → 完成品を渡して終わりにしない。日本語でやさしく説明し、**テスト（質問して本人に答えてもらう）で理解を確かめる**
   - 参照：`C:\Users\kinos\.claude\projects\C--UnityProjects-PerceptionTestHDRP\memory\supervisor-genai-and-understanding.md`
2. **説明は日本語、平易に。** 学生はシンプルで分かりやすい説明を求める。専門用語は言い換えるか、すぐ説明する
3. **言いすぎない。** 確かめていないことは「考えられる」「未確認」と書く。数字は必ずファイルから取る
4. **事前登録（protocol）を守る。** 本番の判定（H1〜H5）は変えない。追加の実験は **test を使わず**、val と H5 セットだけで評価し、「補足（探索的）」として報告する。参照：`Docs/encoder_fix/protocol.md`（追記 1〜14）
5. **コミット・push は、頼まれたときだけ。** 今のブランチは `todo6-ur5e`

---

## 1. 研究の前提

### 問い
ロボットが動く前に「その動きで物がどうなるか」を予想するモデル（world model）に、動き（action）を渡すとき、**ロボットのどこまでを渡すべきか**。
- **範囲**：手先（グリッパー）だけ か 腕全体 か ← **論文の主な問い**
- **形式**：数値 か 画像（ロボットの形を描いた絵）か ← 補足の問い
- この 2×2 = 4 モデルを、動きを読む部分以外は同じにして比べる

### 3 つのタスク（Unity の物理シミュレーション、UR5e、固定カメラ 1 台）
| | 内容 | 「当たる」の意味 | 「成功」の意味 |
|---|---|---|---|
| Task 1 | 箱を押す。横に円柱（ない場面もある） | 腕が円柱に当たる | 箱がゴールに届く |
| Task 2 | りんごを棚の区画のかごに入れる | 腕が棚に触れて止まる | りんごがかごに入る |
| Task 3 | 前腕で背の高い箱を押す | 前腕が箱に触れる | 箱が倒れる（30° 以上） |

### matched pair（この研究の中心の仕掛け）
手先の通り道は同じ（差 < 0.15 mm）で、ひじ（IK の解）だけ違う 2 本の動き。手先だけのモデルには同じ入力に見える。**H5 = 片方だけ当たる組で、どっちが当たるかを見分けられるか**（balanced accuracy、0.5 = 当てずっぽう）。

### モデル（入力 → 出力）
- 入力 1：動く前のシーン（色 ＋ 奥行きの画像、128×128）。**最初に 1 回だけ**
- 入力 2：ゴール（**数字**）。最初に 1 回だけ
- 入力 3：計画した動き。**時間の流れがあるのはこれだけ**。4 つのモデルで違うのはここだけ
  - 画像版：各時刻のロボットの形（mask）＋ 奥行き。手先版はグリッパーだけ、腕全体版は腕全体を描く
  - 数値版：手先 7 次元（位置 3 ＋ 回転 4）/ 腕全体 69 次元（関節角 6 ＋ 9 点の位置と回転）
- 出力：当たるか（確率）、物体の最終位置、成功するか（確率）、最終の形、接触点。**最終の状態だけ**を 1 回予想
- 正解は Unity の物理シミュレーションで実際に動かして記録したもの
- Task 1 で円柱がない場面では、「当たるか」は学習にも評価にも使わない

### CNN（今の本番）
- 自作の小さな CNN（事前学習なし）。畳み込み 5 層（128 → 32 px）、GroupNorm、SiLU
- 位置を残す工夫：CoordConv（座標チャンネルを足す）＋ spatial softmax（Levine et al. 2016 の方法）
- 出力 128 次元。**シーンの画像と腕の画像を別々の CNN で読み、最後にベクトルをつなげる（late fusion）**
- 数値の動き：1D CNN 3 層。ゴール：小さな全結合。まとめ：全結合 2 層（256）
- 時間方向のまとめ方は、base / attention / GRU / Transformer × 学習率 2 から val の損失で選んだ（画像・数値とも同じルール）
- 参照：`Learning/wm_encoder_study.py`（`SSImgEnc`、`StudyWM`）、`Learning/wm_smoke_train.py`（`NumEnc`、`conv`）、`Docs/encoder_fix/report.md`

---

## 2. ここまでの結果（数字は参照ファイルから）

### 範囲（主な結論）
- 腕全体の効果は、**結果が腕にどれだけ依存するか**で大きくなる。Task 1・3 で大きく、Task 2 ではほぼ差なし。数値でも画像でも同じ向き
- 衝突の予想（balanced accuracy、test、5 seed、25 枚の等間隔）

| | 手先・数値 | 腕全体・数値 | 手先・画像 | 腕全体・画像 | 全部「当たる」 |
|---|---|---|---|---|---|
| Task 1 | 0.80 | 0.87 | 0.76 | 0.84 | 0.50 |
| Task 2 | 0.70 | 0.73 | 0.67 | 0.69 | 0.50 |
| Task 3 | 0.55 | 0.88 | 0.54 | 0.78 | 0.50 |

- **F1 だけで見せると、Task 2（正例 74%）では「全部当たる」と答えても F1 0.85 になり、誤解される。** そのため表の主役は balanced accuracy にした（結果を見たあとの見せ方の選択。事前登録の衝突の判定 H2 は AUPRC）
- 参照：`Docs/metrics_table/metrics_all_tasks.md`・`.json`、各 `Docs/encoder_fix/results_*/test_judgement.md`

### 時刻の取り方 3 条件（protocol 追記 14）
- 1 秒に 1 枚 / 25 枚の等間隔 / 1 秒に 10 枚 で、全モデルを学習し直した。**結論は 3 条件とも同じ**
- 25 枚の等間隔は、Task 1 で約 2〜3 枚/秒、Task 2・3 で約 7 枚/秒（動きの長さが違うため）。25 という数は、以前 GPU のメモリから決めたもの。**25 枚を「メイン」と呼ばないこと**（学生がまだ決めていない）
- Task 3 で 10 Hz にすると F1 が少し下がって見えるのは、5 seed のばらつきの範囲内
- 参照：`Docs/metrics_table/metrics_sampling.md`・`.json`、`Learning/wm_sampling_table.py`

### 画像 vs 数値（指導教員が一番引っかかっていた点）
- 「画像が劣る」は言いすぎ。Task 1 では、危険な動きを並べる力（AUPRC）は同じ（画像 0.828、数値 0.824）。差が出るのは H5（数値 0.842、画像 0.719）
- 画像は全タスクで、数値と同じくらいか下。はっきり上回る条件はない
- **学習なしの簡単なルール**（モデルと同じ入力画像だけで、円柱を色で見つけ、腕と重なる画素の奥行きを比べる）で H5 = **0.887**（val 0.914）。H5 と同じ問題・同じ 113 組。→ 答えは入力にある。モデルが使いきれていない
- 偏り（wrist-up 側を当たりやすいとする）は**数値・画像の両方**にある。引いても画像の差は残る
- 重ねて読ませる追加実験（early fusion）で H5 0.603 → 0.687（val・H5 セット、test なし）。ただしゴールの絵も一緒に足しているので、効いた理由は分けられていない
- 参照：`Docs/thesis_prep/02_why_image_loses_ja.md`、`Docs/analysis_20261123/`、`Docs/analysis_20261111/image_diagnosis_and_related_work.md`（※この古いメモの Khansari の説明は誤り。下の 3 章を参照）

### 先行研究の CNN との比較（(a)、済み）
- 6 本を PDF の本文で確認して表にした：Levine 2016、Agrawal 2016、Finn 2016、Khansari 2020、Zeng 2020（Transporter）、Ganapathi 2022
- 自分の CNN は Levine 型（小さい、spatial softmax、late fusion）
- 動きを画像で表して勝った研究（Khansari）は、**別々に読んで 32×32 の特徴マップのまま合わせる（mid fusion）**。以前のメモの「入力で重ねる」は誤り
- Khansari だけは PDF を直接読めず、HTML 版を読んだ結果。学生に Fig. 5・6 を自分で確認するよう伝えてある
- 参照：**`Docs/thesis_prep/04_cnn_comparison_ja.md`**（必読）

---

## 3. 指導教員のフィードバック（2026-11-24 前後）

1. What architecture CNN using now → 説明できるようにする（フェーズ 0）
2. Compared to other CNN architecture based on previous similar research → (a) 文献の比較は済み、(b) 実験で比べる（フェーズ 1）
3. Pick 1 paper very deeply to support your thesis argument → 最後に（フェーズ 2）

---

## 4. これからやること（ロードマップ）

提出：**2027-01-15（Osiris）**。口頭試問：1 月 18〜29 日。評価：過程 30% / 論文 40% / 口頭試問 30%。

### フェーズ 0：自分のモデルを説明できるようにする（〜12/2）
- **テスト形式**で進める：1 問ずつ質問 → 学生が自分の言葉で答える → 合っている所・足りない所を返す。間違えた問題は後でもう一度
- 範囲：CNN（何層・何の工夫・なぜ）、入力と出力、数値版、late fusion、先行研究との違い（04 のメモ）
- ゴール：「どんな CNN か」を理由まで含めて 30 秒で言える。細かいチャンネル数の暗記は不要

### フェーズ 1：CNN の比較実験 (b)（12/2〜12/10）
試す作り（04 のメモ §5）：
| | 作り | 対応する先行研究 |
|---|---|---|
| ① | 今の本番（late fusion） | Levine（基準、既存の結果を使う） |
| ② | **mid fusion**：シーンと腕を別々の CNN で読み、32×32 の特徴マップのまま合わせてから spatial softmax | Khansari、Finn |
| ③ | early fusion、**ゴールの絵なし** | 前の追加実験の対照 |
| ④ | ②か③ ＋ 深い CNN（ResNet-18 程度） | Transporter、Ganapathi |

- 条件：Task 1、腕全体・画像、5 seed、本番と同じ学習設定（`main_ss5` と同じ lr 3e-4、early stopping、`--epochs 40`、25 枚の等間隔のキャッシュ）
- 評価：**val と H5 セットだけ**（test は使わない）。H5 の balanced accuracy と衝突の AUPRC
- 実装の起点：`Learning/wm_encoder_study.py` の `StudyWM`。既存の `enc == "fused"`（early fusion）が参考になる（`forward` の中で `goal_heatmap` を足している所を外したものが ③）。新しい plan を `plan()` に追加する
- 前の early fusion の結果：`Docs/encoder_fix/results_fused_ss5/summary.md`、評価スクリプトは `Learning/wm_h5_deep.py`・`Learning/wm_eval_val.py`
- 始める前に、protocol に追記を書いてコミット（データを見る前に、何を比べて何で判断するかを書く。今までの追記の書き方に合わせる）
- 学習時間の目安：画像モデル 1 回 10〜20 分（ローカル RTX 4060、RAM 32 GB）。Task 1 の 25 枚のキャッシュならローカルで回せる
- 結果は表にまとめ、学生が説明できるように平易に解説する
- **このあと実験は凍結**（Rekha と相談）。12/10 を過ぎそうなら作りの数を減らす

### フェーズ 2：1 本の論文を深く読む（12/8〜12/12）
- 候補：**Ganapathi et al. 2022**（関節 vs 手先。肘のタスクで関節 98.4% vs 手先 38.6%、掃くタスクで手先 79.4% vs 関節 44.3%。範囲の主張を直接支える）。もう 1 つは Khansari 2020（画像 vs 数値）
- 学生が選ぶ。問題・方法・結果・自分の研究との同じ所と違う所を、本人が説明できるようにする
- PDF：`https://arxiv.org/abs/2203.01983`

### フェーズ 3：論文を書く（12/10〜1/5）
- 生成 AI で手伝ってよい（Rekha OK）。ただし学生が中身を説明できることが前提
- 順番の案：方法 → 結果 → 考察 → 序論（学生が書く予定）→ 要旨
- 既存の下書き：`Docs/thesis/00_abstract.md`〜`05_discussion.md`（11 月中旬のもの。最新の結果に合わせて更新が必要）
- テンプレートの章立て：Abstract（約 250 語）、Introduction、Background（任意）、Methods、Results、Discussion、Acknowledgments、Data and source code、Bibliography、Appendix。参考文献は APA か IEEE（学生が決める）
- 方法の章で書くこと：
  - 件数の数え方を分ける（Task 2・3 は同じ実行を A / B の 2 行に記録しているので、件数が 2 倍に見える）
  - H5 の判定ルール（balanced）を決めたのは、val と H5 セットを見たあと・test の前（protocol 追記 7・8）
  - 表の主役を balanced accuracy にしたのは見せ方の選択（事前登録の H2 は AUPRC）
- 準備メモ：`Docs/thesis_prep/01_research_planner_ja.md`

### フェーズ 4：仕上げと提出（1/5〜1/15）
- Rekha の指摘の反映、図・参考文献・表紙（名前、学生番号、評価者）

### フェーズ 5：口頭試問の準備（1/15〜）
- 発表スライド（下の Week 13 のスライドが土台）、想定問題のテスト

---

## 5. 今の状態・残っている小さな作業

- **コミットしていないファイル**：`Docs/progress_20261123_ja.md`（今週の報告）、`Docs/slides_week13/`（スライド用の画像）、`Docs/thesis_prep/04_cnn_comparison_ja.md`、`Learning/fig_slides.py`。学生に聞いてからコミット
- **スライド（Week 13）**：claude.ai の Artifact `https://claude.ai/artifact/6MHiun5NJpbeEzofSGDBQT`（6 枚：入力と出力 / モデルの中身 / 時刻の取り方 / 成績表 / H5 の matched pair / 簡単なルール）。元ファイルは前のセッションの scratchpad にあったので、直すときは Artifact の read で取り直す。画像は `Learning/fig_slides.py` で作り直せる
- **RunPod**：pod を terminate したか、ストレージの課金が残っていないかを学生に確認。pod 専用の鍵 `~/.ssh/runpod_ed25519`（パスフレーズなし）がまだ残っている → 不要なら消す（学生に確認してから）
- **描き直しのファイル**（各シーンの `actions_rerender/`、8.8 GB）：消すかは保留（作り直すと Unity で約 3 時間）
- 早めに Rekha と決めること：実験の凍結、論文で主な結果にする条件（時刻の取り方）

---

## 6. 主な参照ファイル一覧

| 内容 | ファイル |
|---|---|
| 仮説・判定ルール・実行の記録 | `Docs/encoder_fix/protocol.md`（追記 1〜14） |
| プロジェクト全体の説明 | `README.md`、`Docs/progress_20261122_ja.md`（先週まで） |
| 今週の報告（最新） | `Docs/progress_20261123_ja.md` |
| 全タスクの指標 / 時刻の取り方 3 条件 | `Docs/metrics_table/metrics_all_tasks.md`、`metrics_sampling.md` |
| 画像 vs 数値の説明 | `Docs/thesis_prep/02_why_image_loses_ja.md` |
| 外部レビューの依頼文 | `Docs/thesis_prep/03_review_request_image_vs_numeric.md` |
| 先行研究の CNN との比較 | `Docs/thesis_prep/04_cnn_comparison_ja.md` |
| 研究の設計図（序論の材料） | `Docs/thesis_prep/01_research_planner_ja.md` |
| モデルのコード | `Learning/wm_encoder_study.py`、`Learning/wm_smoke_train.py`、`Learning/wm_dataset.py` |
| 予測・判定・表 | `Learning/wm_predict.py`、`Learning/wm_test_judge.py`、`Learning/wm_metrics_table.py`、`Learning/wm_sampling_table.py` |
| 簡単なルール / 並べる力と見分ける力 | `Learning/wm_img_depth_rule_single.py`、`Learning/wm_rank_vs_pair.py` |
| 学習データ（Task 1、25 枚） | `Episodes/_main_v1v2/_cache/wm_128x25.h5`（分け方 `wm_128x25_splits.json`） |
| 学生の理解に関する方針 | `C:\Users\kinos\.claude\projects\C--UnityProjects-PerceptionTestHDRP\memory\supervisor-genai-and-understanding.md` |

## 7. 環境

- Windows 11、Python 3.11（`py -3.11`）、PyTorch 2.5.1+cu121、RTX 4060 Laptop（8 GB）、RAM 32 GB
- 日本語を出力するスクリプトは `PYTHONIOENCODING=utf-8` を付ける
- Unity プロジェクト：`C:\UnityProjects\PerceptionTestHDRP`（Library は削除済み。次に開くと作り直しで時間がかかる）
