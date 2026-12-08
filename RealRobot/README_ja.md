# RealRobot（実機テスト用）

ロボットは動かさない。状態を読むだけ。

1. フォルダごとラボPCにコピー（USB）
2. `bash setup.sh`（1回だけ）
3. `source .venv/bin/activate`
4. `python ur_read_test.py --ip <ロボットのIP>`
5. 結果は `logs/` に入る

`sample_plans/` は scene_0001 の matched pair（c000 手首下・当たらない / c001 手首上・当たる）。
