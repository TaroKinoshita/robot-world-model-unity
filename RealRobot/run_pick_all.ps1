# 赤いキューブを全部つまんで戻す（1回の実行で全部。質問なし。ロボットが動く）
# 先に: ペンダントで External Control を再生、red_cube_detector.py が動いていること、非常停止の近くにいること。
# ログ: RealRobot\logs\pick_auto_<時刻>.log   途中の状態: RealRobot\logs\pick_auto_state.json
#   .\run_pick_all.ps1                 # 全部
#   .\run_pick_all.ps1 -StartCube 2    # 止まったあと、キューブ 2 から再開
param([int]$StartCube = 0)
$Host.UI.RawUI.WindowTitle = "全キューブ自動 (ロボットが動く)"
wsl -d Ubuntu -e bash -ic "cd /mnt/c/UnityProjects/PerceptionTestHDRP/RealRobot; python3 pick_all_auto.py --start-cube $StartCube"
