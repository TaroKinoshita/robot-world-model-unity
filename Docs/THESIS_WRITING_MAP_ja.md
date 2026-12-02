# 論文を書くための地図（2026-12-02）

*目的：論文を書き始めるにあたって、「どの章に、どのファイルの、どの数字を使うか」と「今の下書きのどこが古いか」を 1 枚にまとめる。*

*ファイルは動かしていない。protocol・スクリプト・メモの中に、ファイルの場所を書いた所がたくさんあるため。動かすと、記録のつながりが切れる。*

---

## 1. 今の状態

- **実験はすべて終わった。**
  - 本番：Task 1〜3 × 4 モデル × 5 seed。test で判定済み（protocol 追記 8〜10・12・13）
  - 追加の分析：時刻の取り方（追記 14）、CNN の作りの比較（追記 15・16）
- **論文の下書き**（`Docs/thesis/00〜05`、英語）は **11/15 の版**。
  - 本番の結果は入っている。
  - 追記 14〜16（11/22 以降）の結果は、まだ入っていない。
- 締め切りと評価の配分：論文 40% ・発表 30% ・過程 30%。発表は 2027 年 1 月 18〜29 日。

## 2. 章ごとの、元にするファイル

| 章 | 下書き | 元にするファイル（数字の出どころ） |
|---|---|---|
| 要旨・1 章 はじめに | `thesis/00_abstract.md`、`01_introduction.md` | `README.md`（研究の一行の答え）、`THESIS_HANDOFF.md` §1 |
| 2 章 関連研究 | `thesis/02_related_work.md` | `thesis_prep/04_cnn_comparison_ja.md`（7 本の CNN の作り）、`thesis_prep/08_core_papers_ja.md`（IKP と Khansari）、`thesis_prep/05_why_custom_cnn_ja.md`（Hansen 2023・Parisi 2022）、`encoder_fix/cnn_design.md` |
| 3 章 方法（シミュレーション・データ） | `thesis/03_methods.md` §3.1〜3.4 | `THESIS_HANDOFF.md` §2〜6・§9、`thesis_prep/09_unity_project_from_zero_ja.md`、`P3_matched_pair.md`、`P4B_determinism_push.md`、`P4B_input_spec.md`、`task2/`、`task3/` |
| 3 章 方法（モデル） | `thesis/03_methods.md` §3.5 | `thesis_prep/06_model_architecture_ja.md`、`encoder_fix/protocol.md` §1〜3・追記 3〜6、`encoder_fix/results_es_v1/summary.md`（SS・goal の決め方の経緯） |
| 3 章 方法（評価・仮説） | `thesis/03_methods.md` §3.6〜3.7 | `encoder_fix/protocol.md` 追記 7〜10（H5 の balanced を決めた順番も書く） |
| 4 章 結果（本番） | `thesis/04_results.md` | `metrics_table/metrics_all_tasks.md`、`encoder_fix/results_main_v1v2_ckpt/`（Task 1）、`results_t2/`、`results_t3/` |
| 4 章 結果（追加：時刻の取り方） | **まだない** | `metrics_table/metrics_sampling.md`、`figures_simple/fig_sampling.png`、protocol 追記 14 |
| 4 章 結果（追加：CNN の作り） | **まだない** | `encoder_fix/results_cnn_cmp/summary.md`・`compare.md`・`fig_h5_balanced.png`、protocol 追記 15・16 |
| 5 章 考察 | `thesis/05_discussion.md` | `analysis_20261111/`（学習なしのルール）、`analysis_20261123/`、`thesis_prep/02_why_image_loses_ja.md`、`thesis_prep/10_week13_report_ja.md` |
| 図 | `thesis/fig/` | `figures_simple/`、`results_cnn_cmp/fig_h5_balanced.png`、`slides_week13/img/` |

## 3. 今の下書きで、直す必要がある所

| 場所 | 何が古いか | 直し方 |
|---|---|---|
| `02_related_work.md` 30 行目 | Khansari を「観測と同じ CNN に重ねる」（early fusion）と書いている | **間違い。** 本文では別々の塔で読み、32×32 で重ねる（mid fusion）。`04_cnn_comparison_ja.md` の「前の説明の訂正」 |
| `03_methods.md` §3.5 | spatial softmax・CoordConv と、その根拠（Levine 2016、Liu 2018）が書かれていない。自作 CNN にした理由もない | `05_why_custom_cnn_ja.md`、`06_model_architecture_ja.md` から足す |
| `04_results.md` | 時刻の取り方（追記 14）と CNN の作り（追記 15・16）の結果がない | 「追加の分析」の節を足す。本番の判定とは分ける |
| `05_discussion.md` §5.3「なぜ画像が弱いか」 | early fusion の +0.08 までで止まっている | mid fusion（0.603 → 0.845）、ゴールの絵なしの対照、数値の mid（0.775）を足す。H3 の本番の判定と向きが逆になることを、どう書くか決める |
| `05_discussion.md` §5.5 限界 | CNN の比較の限界がない | 探索的・test なし・追記 16 は 15 を見てから決めた・Task 1 だけ |

## 4. 論文を書く前に決めること

1. **H3（画像か数値か）の書き方。**
   - 本番の判定：画像は数値に勝たなかった。
   - 追加の分析：同じ合わせ方（mid fusion）にすると、画像の方が上。
   - 案：本番の判定はそのまま書く。追加の分析は「late fusion という作りの限界を示す」として、考察で扱う。
2. **追加の分析を、結果の章に入れるか、考察の章に入れるか。**
3. **指導教員に確認すること**：上の 1・2 と、章立て。

## 5. Docs の中身（どれが今も使うものか）

| 種類 | フォルダ・ファイル | 状態 |
|---|---|---|
| **全体の引き継ぎ（一番大事）** | `THESIS_HANDOFF.md` | 今も正しい。全期間の経緯と仕様 |
| 実験の決め事 | `encoder_fix/protocol.md` | 今も正しい。追記 1〜16 |
| 結果（本番） | `encoder_fix/results_main_v1v2_ckpt/`、`results_t2/`、`results_t3/`、`metrics_table/` | 論文に使う |
| 結果（追加の分析） | `encoder_fix/results_*_hz1`・`_hz10`、`results_cnn_cmp/`、`results_fused_ss5/` | 論文に使う |
| 結果（途中の試し） | `encoder_fix/results`、`results_es_v1`、`results_fused_pilot`、`results_main_ss`、`results_main_v1`、`results_main_v1v2` | 経緯の説明にだけ使う |
| 論文の下書き | `thesis/` | 11/15 の版（3 節の所が古い） |
| 説明用のメモ（日本語） | `thesis_prep/01〜10` | 発表と質疑の準備用 |
| 開発の記録（10 月） | `P1.5〜P6_P14` の各 md、`report_20261018/`、`interim_20261030/` | 経緯の説明にだけ使う |
| 進捗・報告 | `progress_*`、`report_20261108/`、`HANDOFF_20261130_ja.md`、`slides_week13/` | 記録 |
| データの説明 | `data_v1v2/`、`data_h5_v1/`、`mass_production/`、`task2/`、`task3/` | 方法の章に使う |
| 分析 | `analysis_20261111/`、`analysis_20261123/` | 考察の章に使う |
