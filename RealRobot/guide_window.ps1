# 基準点の案内を、見やすい PowerShell ウィンドウで出す（ロボットは動かない）
#   .\guide_window.ps1 -X -0.2 -Y -0.6
param([double]$X = -0.2, [double]$Y = -0.6)
$Host.UI.RawUI.WindowTitle = "基準点の案内 ($X, $Y)"
wsl -d Ubuntu -e bash -ic "cd /mnt/c/UnityProjects/PerceptionTestHDRP/RealRobot; python3 run_plan.py --guide=$X,$Y"
