"""2-page must-print lab sheet: page 1 = steps and commands, page 2 = record table. A4."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.backends.backend_pdf import PdfPages
font_manager.fontManager.addfont("C:/Windows/Fonts/YuGothM.ttc")
plt.rcParams["font.family"] = font_manager.FontProperties(fname="C:/Windows/Fonts/YuGothM.ttc").get_name()
A4 = (8.27, 11.69)
OUT = "C:/UnityProjects/PerceptionTestHDRP/Docs/real_robot/print/lab_sheet.pdf"

STEPS = """ラボ当日の手順（Task 1・円柱なし・手首下）

■ 起動（PC）
  1. LAN を挿す（PC 192.168.1.10 / ロボット 192.168.1.118）
  2. PowerShell：RealRobot\\start_all.ps1   → ドライバ・MoveIt・カメラが窓で開く
  3. ペンダント：External Control を 停止 → 再生（▶）。スライダー 30%
  4. PowerShell：RealRobot\\check_ready.ps1  → 全部 OK を確認

■ 1 配置の流れ（03 → 05 → 07）　※全部 Claude がタブから動かす
  1. 机の上の箱をどける（腕が机から 3 cm を通る）
  2. 角の印つけ（自動）：指先が角 4 つへ。各 20 秒止まる → 真下にテープで印
       bash mark_layout.sh 03
  3. 箱を 4 つの印にのせる → 「置いた」と言う → カメラで確認
  4. 押す（自動・10 秒カウントダウン）→ 箱に触らず「終わった」→ カメラで記録
       bash push_again.sh scene_0011 c000 run_L03_wrist_down_1
  5. 動画を撮る。下の表に書く

  配置 → scene：03 = scene_0011 / 05 = scene_0015 / 07 = scene_0019（候補 c000 = 手首下）
  基準点 1・2 と 配置 03 の印は、机に残っている

■ 止まったとき
  ・「Controller is not running」→ ペンダントで 停止 → 再生
  ・PC が固まった → 非常停止 → 再起動 → start_all.ps1 → check_ready.ps1
  ・y は半角でも全角でもよい。1 回押したら次の質問が出るまで待つ

■ 摩擦の直接測定（5 分・ロボット不要）
  箱をのせた天板（なければ同じ素材の板）をゆっくり傾け、滑り出した角度を
  スマホの水平器で読む × 3 回。μ = tan(角度)

■ 帰る前
  ペンダントで停止（■）。基準点のテープは残す。"""


def text_page(pdf, txt):
    fig = plt.figure(figsize=A4)
    fig.text(0.07, 0.96, txt, va="top", fontsize=9.5, linespacing=1.55)
    pdf.savefig(fig)
    plt.close(fig)


with PdfPages(OUT) as pdf:
    text_page(pdf, STEPS)
    fig = plt.figure(figsize=A4)
    fig.text(0.07, 0.96, "記録表", fontsize=14, va="top")
    cols = ["配置", "手首", "回", "時刻", "動画", "押せた？", "箱は転がった？", "メモ"]
    rows = [[f"0{l}", "下", str(r), "", "", "", "", ""] for l in (3, 5, 7) for r in (1, 2)]
    rows += [["", "", "", "", "", "", "", ""] for _ in range(6)]
    ax = fig.add_axes([0.05, 0.42, 0.9, 0.5])
    ax.axis("off")
    t = ax.table(cellText=rows, colLabels=cols, loc="upper center", cellLoc="center",
                 colWidths=[0.07, 0.07, 0.05, 0.1, 0.1, 0.12, 0.17, 0.32])
    t.scale(1, 2.1)
    t.set_fontsize(9)
    fig.text(0.07, 0.36, "摩擦（傾けて測る）：  1 回目 ____°    2 回目 ____°    3 回目 ____°    使った板：__________", fontsize=10)
    fig.text(0.07, 0.31, "気づいたこと：", fontsize=10)
    pdf.savefig(fig)
    plt.close(fig)
print(OUT)
