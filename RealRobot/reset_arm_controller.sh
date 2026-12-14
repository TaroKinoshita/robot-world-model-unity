#!/usr/bin/env bash
# 関節の制御プログラム (scaled_joint_trajectory_controller) を入れ直して、「今の姿勢」を保持の基準にする。
# フリードライブで腕を動かしたあと、External Control を再生する前に使う。ロボットは動かない。
set -e
svc=/controller_manager/switch_controller
t=controller_manager_msgs/srv/SwitchController
ros2 service call $svc $t "{deactivate_controllers: [scaled_joint_trajectory_controller], strictness: 2}"
sleep 1
ros2 service call $svc $t "{activate_controllers: [scaled_joint_trajectory_controller], strictness: 2}"
ros2 service call /controller_manager/list_controllers controller_manager_msgs/srv/ListControllers "{}" | tr ',' '\n' | grep -E "name='|state='" | paste - - | grep -E "trajectory|forward"
