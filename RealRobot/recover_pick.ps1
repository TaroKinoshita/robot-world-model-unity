# フリーズ・停止のあとの復旧: キューブを持っていれば下ろして開く、そのあと上へ（動く前に毎回 y）
$Host.UI.RawUI.WindowTitle = "復旧 (y で動く)"
wsl -d Ubuntu -e bash -ic "cd /mnt/c/UnityProjects/PerceptionTestHDRP/RealRobot; python3 recover_pick.py"
