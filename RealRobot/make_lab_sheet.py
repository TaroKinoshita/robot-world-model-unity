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

STEPS = """ラボ当日の手順（Task 1・箱と円柱・8 配置）

■ 起動（PC）
  1. LAN を挿す（PC 192.168.1.10 / ロボット 192.168.1.118）
  2. PowerShell：RealRobot\\start_all.ps1   → ドライバ・MoveIt・カメラが窓で開く
  3. ペンダント：External Control を 停止 → 再生（▶）。スライダー 30%
  4. PowerShell：RealRobot\\check_ready.ps1  → 全部 OK を確認

■ 1 配置の流れ（Claude が  bash run_layout.sh 03  を起動。あとは画面の指示どおり）
  1. 机を空にする（箱・円柱・古いテープをどける）→ Enter
  2. 指先が 8 か所へ。各 20 秒止まる → 真下にテープ
       c0〜c3 = 箱の角 / y0〜y3 = 円柱のふち
  3. 腕が開始の姿勢へ
  4. 箱を c の印、円柱を y の印に置く → Enter → カメラで置き方を確認
  5. 動画を撮って Enter → 10 秒後に手首下で押す → 腕は円柱をよけて戻る → カメラで記録
  6. 箱と円柱を印に戻す → Enter → 手首上で押す → 同じく記録
  7. 当たったか・箱が転がったかを、下の表に書く

  順番：03 → 05 → 07 → 01（手首上だけ当たる）、02 → 04 → 06 → 08（両方当たる）
  1 配置 約 10 分。机の基準点 1・2 のテープは、はがさない

■ 止まったとき
  ・「Controller is not running」→ ペンダントで 停止 → 再生 → 同じコマンドをもう一度
  ・置き方が 5 mm 以上ずれた → 直して Ctrl+C → もう一度
  ・PC が固まった → 非常停止 → 再起動 → start_all.ps1 → check_ready.ps1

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
    cols = ["配置", "手首", "回", "時刻", "動画", "円柱に当たった？", "箱は転がった？", "メモ"]
    rows = [[f"0{l}", w, "1", "", "", "", "", ""] for l in (3, 5, 7, 1, 2, 4, 6, 8) for w in ("下", "上")]
    rows += [["", "", "", "", "", "", "", ""] for _ in range(4)]
    ax = fig.add_axes([0.05, 0.42, 0.9, 0.5])
    ax.axis("off")
    t = ax.table(cellText=rows, colLabels=cols, loc="upper center", cellLoc="center",
                 colWidths=[0.07, 0.07, 0.05, 0.1, 0.1, 0.12, 0.17, 0.32])
    t.scale(1, 1.6)
    t.set_fontsize(9)
    fig.text(0.07, 0.36, "摩擦（傾けて測る）：  1 回目 ____°    2 回目 ____°    3 回目 ____°    使った板：__________", fontsize=10)
    fig.text(0.07, 0.31, "気づいたこと：", fontsize=10)
    pdf.savefig(fig)
    plt.close(fig)
print(OUT)
