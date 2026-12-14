# PC の再起動・フリーズのあと、全部を見える窓で起動し直す（ロボットは動かない）
#   UR ドライバ / MoveIt (RViz なし: PC を軽くする) / 赤キューブ検出
# そのあと: ペンダントで External Control を 停止 -> 再生
param([switch]$Rviz)
$rr = "C:\UnityProjects\PerceptionTestHDRP\RealRobot"
wsl --shutdown
Start-Process powershell -ArgumentList '-NoExit','-Command','$Host.UI.RawUI.WindowTitle = \"ROS 2 UR driver\"; wsl -d Ubuntu -e bash -ic \"ros2 launch ur_robot_driver ur_control.launch.py ur_type:=ur5e robot_ip:=192.168.1.118 reverse_ip:=192.168.1.10 launch_rviz:=false kinematics_params_file:=/home/taro/ur_calib/ur5e_calibration.yaml\"'
Start-Sleep 8
$rv = if ($Rviz) { "true" } else { "false" }
Start-Process powershell -ArgumentList '-NoExit','-Command',"`$Host.UI.RawUI.WindowTitle = 'MoveIt'; wsl -d Ubuntu -e bash -ic 'export LIBGL_ALWAYS_SOFTWARE=1; ros2 launch ur_moveit_config ur_moveit.launch.py ur_type:=ur5e launch_rviz:=$rv'"
Start-Process powershell -WorkingDirectory $rr -ArgumentList '-NoExit','-Command','$Host.UI.RawUI.WindowTitle = \"赤いキューブの検出 (動かない)\"; py -3.11 red_cube_detector.py'
Write-Host "started. Now on the pendant: Stop -> Play External Control. Then: .\check_ready.ps1"
