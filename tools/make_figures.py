#!/usr/bin/env python3
"""docs/images/ の図を作る。matplotlib と日本語フォント(原ノ味角ゴシックなど)が必要。

  python3 tools/make_figures.py
"""
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.patches import FancyBboxPatch

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "examples", "python"))
BLUE, ORANGE, GRAY, PALE, PALE_O = "#257de0", "#f47230", "#667080", "#e6f0fc", "#fdebe1"

names = {f.name for f in font_manager.fontManager.ttflist}
for name in ("Harano Aji Gothic", "Noto Sans CJK JP", "IPAexGothic"):
    if name in names:
        plt.rcParams["font.family"] = name
        break
else:
    for path in font_manager.findSystemFonts():
        if "HaranoAjiGothic-Regular" in path:
            font_manager.fontManager.addfont(path)
            plt.rcParams["font.family"] = "Harano Aji Gothic"
plt.rcParams["axes.unicode_minus"] = False


def canvas(w, h, xmax, ymax):
    fig, ax = plt.subplots(figsize=(w, h))
    ax.set_xlim(0, xmax)
    ax.set_ylim(0, ymax)
    ax.axis("off")
    return fig, ax


def box(ax, x, y, w, h, text, fill=PALE, edge=BLUE, size=11, color="black"):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=0.12", fc=fill, ec=edge, lw=1.5))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=size, color=color, linespacing=1.4)


def arrow(ax, a, b, text="", color=GRAY, dx=0, dy=0.15, style="-|>", curve=0, size=9.5, ha="center", ls="-"):
    ax.annotate("", xy=b, xytext=a, arrowprops=dict(arrowstyle=style, color=color, lw=1.8, ls=ls, shrinkA=0, shrinkB=0,
                                                 connectionstyle=f"arc3,rad={curve}"))
    if text:
        ax.text((a[0] + b[0]) / 2 + dx, (a[1] + b[1]) / 2 + dy, text, ha=ha, va="center", fontsize=size, color=color)


def save(fig, path):
    path = os.path.join(ROOT, "docs", "images", path)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fig.savefig(path, dpi=130, bbox_inches="tight", facecolor="white", metadata={"Software": None})
    plt.close(fig)
    print(os.path.relpath(path, ROOT))


def ring():
    fig, ax = canvas(10, 3.6, 20, 7)
    box(ax, 0.3, 2, 3, 3, "マスター\n(PC の NIC)", PALE_O, ORANGE)
    for i in range(3):
        x = 5.3 + i * 5
        box(ax, x, 1.6, 3.4, 3.8, "")
        ax.text(x + 1.7, 5.8, f"スレーブ {i + 1}", ha="center", fontsize=11)
        box(ax, x + 0.9, 3.75, 1.6, 0.9, "処理", BLUE, BLUE, 10, "white")
        ax.text(x + 0.12, 4.85, "ポート0", fontsize=7.5, color=GRAY)
        ax.text(x + 3.28, 4.85, "ポート1", fontsize=7.5, color=GRAY, ha="right")
        arrow(ax, (x - 2 if i else 3.3, 4.2), (x + 0.9, 4.2), color=BLUE)
        if i < 2:
            arrow(ax, (x + 5, 2.5), (x, 2.5), color=ORANGE)
        else:
            ax.plot([x + 2.5, x + 3, x + 3, x], [4.2, 4.2, 2.5, 2.5], color=ORANGE, lw=1.8)
    arrow(ax, (5.3, 2.5), (3.3, 2.5), color=ORANGE)
    ax.text(10, 0.8, "行き(青)で読み書きし、最後のスレーブで折り返して、帰り(オレンジ)は素通りする", ha="center", fontsize=11)
    save(fig, "protocol/ring.png")


def frame():
    fig, ax = canvas(11, 4.4, 22, 9)
    def row(y, cells, label):
        x = 0
        for text, w, fill, edge in cells:
            ax.add_patch(plt.Rectangle((x, y), w, 1.5, fc=fill, ec=edge, lw=1.3))
            ax.text(x + w / 2, y + 0.75, text, ha="center", va="center", fontsize=9.5, linespacing=1.3)
            x += w
        ax.text(0, y + 1.75, label, fontsize=10.5, color=GRAY)
    w = "white"
    row(6.4, [("宛先 MAC\n6", 2.6, w, GRAY), ("送信元 MAC\n6", 2.6, w, GRAY), ("0x88A4\n2", 1.8, PALE_O, ORANGE),
              ("長さ・種類\n2", 2.2, PALE, BLUE), ("データグラム 1", 4, PALE, BLUE), ("データグラム 2", 4, PALE, BLUE),
              ("…", 1.4, PALE, BLUE), ("FCS\n4", 1.6, w, GRAY)], "Ethernet フレーム(数字はバイト数)")
    row(2.4, [("Cmd\n1", 1.7, PALE, BLUE), ("Idx\n1", 1.7, PALE, BLUE), ("アドレス\n4", 3.6, PALE, BLUE),
              ("長さ 11 bit\n+ C, M  2", 3.4, PALE, BLUE), ("IRQ\n2", 1.7, PALE, BLUE), ("データ\n0〜1486", 6, PALE, BLUE),
              ("WKC\n2", 2.4, ORANGE, ORANGE)], "データグラム")
    ax.plot([9.2, 0], [6.4, 4.7], color=GRAY, ls=":", lw=1.2)
    ax.plot([13.2, 20.5], [6.4, 4.7], color=GRAY, ls=":", lw=1.2)
    ax.text(0, 1.1, "M = 1 なら、次のデータグラムが続く。WKC は、命令を実行できたスレーブが足していく", fontsize=10.5)
    save(fig, "protocol/frame.png")


def esm():
    fig, ax = canvas(9, 6.4, 18, 13)
    boxes = {"INIT": (6.5, 11, "INIT\n通信の準備なし"), "PREOP": (6.5, 7.7, "PREOP\nメールボックス(SDO)が使える"),
             "SAFEOP": (6.5, 4.4, "SAFEOP\n入力が有効、出力は安全な値"), "OP": (6.5, 1.1, "OP\n入力も出力も有効")}
    for x, y, t in boxes.values():
        box(ax, x, y, 6, 1.6, t)
    box(ax, 0.3, 11, 3.6, 1.6, "BOOT\n(任意) FoE で更新", "white", GRAY, 10)
    arrow(ax, (6.5, 12.1), (3.9, 12.1)); arrow(ax, (3.9, 11.5), (6.5, 11.5))
    for (y, up, down) in ((11, "SM0・SM1(メールボックス)を設定", ""), (7.7, "SDO、PDO、SM2・SM3、FMMU、DC を設定", ""),
                          (4.4, "正しい出力を送り始める", "")):
        arrow(ax, (8.4, y), (8.4, y - 1.7), color=BLUE)
        ax.text(8.1, y - 0.85, up, ha="right", va="center", fontsize=9.5, color=BLUE)
        arrow(ax, (10.6, y - 1.7), (10.6, y), color=GRAY)
    ax.plot([12.5, 14.2, 14.2], [1.9, 1.9, 5.2], color=ORANGE, lw=1.8)
    arrow(ax, (14.2, 5.2), (12.5, 5.2), color=ORANGE)
    ax.text(14.4, 3.5, "異常が起きると\n勝手に落ちる\n(例 0x001B)", fontsize=10, color=ORANGE, va="center")
    ax.text(9.5, 0.3, "上がるのは 1 段ずつ。下がるのは飛ばしてよい。落ちた理由は 0x0134 に残る", ha="center", fontsize=10.5)
    save(fig, "state/esm.png")


def fmmu():
    fig, ax = canvas(10, 4.6, 20, 9.5)
    ax.text(0.2, 8.7, "LRW データグラム(論理アドレス 0〜17)", fontsize=11, color=GRAY)
    cells = [("DO\n0", 1.6, PALE_O, ORANGE), ("ドライブの出力\n1〜8", 6.6, PALE_O, ORANGE), ("DI\n9", 1.6, PALE, BLUE), ("ドライブの入力\n10〜17", 6.6, PALE, BLUE)]
    x, centers = 1.8, []
    for t, w, f, e in cells:
        ax.add_patch(plt.Rectangle((x, 6.7), w, 1.5, fc=f, ec=e, lw=1.5))
        ax.text(x + w / 2, 7.45, t, ha="center", va="center", fontsize=10)
        centers.append(x + w / 2)
        x += w
    for (bx, title, body) in ((0.3, "DO", "0x0F00\n1 バイト"), (5.0, "DI", "0x1000\n1 バイト"), (10.6, "ドライブ", "SM2 0x1100 8 バイト (出力)\nSM3 0x1180 8 バイト (入力)")):
        w = 7.6 if title == "ドライブ" else 3.8
        box(ax, bx, 1.2, w, 2.2, title + "\n" + body, "white", GRAY, 10)
    for c, (tx, col) in zip(centers, ((2.2, ORANGE), (12.6, ORANGE), (6.9, BLUE), (16.2, BLUE))):
        arrow(ax, (c, 6.7) if col == ORANGE else (tx, 3.4), (tx, 3.4) if col == ORANGE else (c, 6.7), color=col)
    ax.text(10, 0.3, "FMMU が「論理アドレスのここは、自分のメモリーのここ」と変換する", ha="center", fontsize=11)
    save(fig, "protocol/fmmu.png")


def syncmanager():
    fig, axes = plt.subplots(1, 2, figsize=(11, 3.6))
    for ax, title in zip(axes, ("メールボックス方式 (SM0, SM1)", "3 バッファー方式 (SM2, SM3)")):
        ax.set_xlim(0, 12); ax.set_ylim(0, 7); ax.axis("off")
        ax.set_title(title, fontsize=12)
    a, b = axes
    box(a, 0.2, 2.7, 2.6, 1.6, "書く側"); box(a, 4.7, 2.7, 2.6, 1.6, "箱 1 つ", PALE_O, ORANGE); box(a, 9.2, 2.7, 2.6, 1.6, "読む側")
    arrow(a, (2.8, 3.5), (4.7, 3.5), color=BLUE); arrow(a, (7.3, 3.5), (9.2, 3.5), color=BLUE)
    a.text(6, 1.3, "読まれるまで、次は書けない(WKC が増えない)\n取りこぼしがない。順番も守る", ha="center", va="center", fontsize=10)
    box(b, 0.2, 2.7, 2.6, 1.6, "書く側"); box(b, 9.2, 2.7, 2.6, 1.6, "読む側")
    for i, t in enumerate(("書き込み中", "最新の完成品", "読み出し中")):
        box(b, 4.5, 4.7 - i * 1.6, 3, 1.3, t, PALE_O if i == 1 else "white", ORANGE, 9.5)
    arrow(b, (2.8, 3.5), (4.5, 5.3), color=BLUE); arrow(b, (7.5, 2.1), (9.2, 3.5), color=BLUE)
    b.text(6, 0.6, "いつでも読み書きできる。古い値は捨て、いつも最新を渡す", ha="center", va="center", fontsize=10)
    save(fig, "protocol/sync-manager.png")


def layers():
    fig, ax = canvas(9.5, 5.6, 19, 11.5)
    rows = [("6. 装置の働き", "CiA 402 の状態、単位、リミット", "statusword 0x6041、0x603F"),
            ("5. 時刻と周期", "DC、SYNC0、ジッター", "0x092C、0x1C32、周期の記録"),
            ("4. プロセスデータ", "PDO、FMMU、SM、WKC", "WKC と期待値"),
            ("3. 状態と設定", "INIT 〜 OP、SDO、SII", "0x0130、0x0134"),
            ("2. フレームとアドレス", "台数、命令、局アドレス", "BRD の WKC、キャプチャー"),
            ("1. 電源・ケーブル・NIC", "リンク、ノイズ、ドライバー", "LED、0x0110、0x0300〜")]
    ax.text(3.1, 11, "層", ha="center", fontsize=11, color=GRAY); ax.text(9.6, 11, "何があるか", ha="center", fontsize=11, color=GRAY)
    ax.text(15.6, 11, "まず見るもの", ha="center", fontsize=11, color=GRAY)
    for i, (a, b, c) in enumerate(rows):
        y = 9.1 - i * 1.7
        box(ax, 0.2, y, 5.8, 1.4, a, BLUE, BLUE, 11, "white"); box(ax, 6.2, y, 6.6, 1.4, b, size=10); box(ax, 13, y, 5.4, 1.4, c, PALE_O, ORANGE, 10)
    arrow(ax, (18.85, 0.7), (18.85, 10.3), color=ORANGE)
    save(fig, "debug/layers.png")


def flow():
    fig, ax = canvas(10.5, 8, 21, 16)
    q = [(14, "スレーブが見つかるか\n(台数は正しいか)", "リンクと台数\nlink.md"),
         (11.2, "WKC が期待値と\n一致するか", "WKC の内訳\nwkc.md"),
         (8.4, "全台が OP か", "起動の失敗: startup.md\n途中で落ちる: op-drop.md"),
         (5.6, "周期が安定しているか\n(抜け、同期エラー)", "ノイズ: link.md\n時刻: timing.md"),
         (2.8, "ドライブが\nOperation enabled か", "drive.md")]
    for i, (y, t, no) in enumerate(q):
        box(ax, 3, y, 6.8, 1.7, t)
        box(ax, 13.5, y, 6.4, 1.7, no, PALE_O, ORANGE, 10.5)
        arrow(ax, (9.8, y + 0.85), (13.5, y + 0.85), "いいえ", ORANGE, dy=0.35)
        arrow(ax, (6.4, y), (6.4, y - 1.1), "はい", BLUE, dx=0.8, dy=0)
    box(ax, 3, 0.2, 6.8, 1.5, "目標値の作り方、単位、\n上の層(ROS 2 など)を疑う", "white", GRAY, 10.5)
    save(fig, "debug/flow.png")


def noise():
    from ecat import Master
    from ecat_sim import Bus
    import labs
    bus = Bus(); m = Master(bus)
    labs.go_op(bus, m)
    bus.noise = (2, 0.05)
    for _ in range(1000):
        try:
            labs.cycle(m)
        except Exception:
            pass
        bus.sleep(0.001)
    bus.noise = None
    fig, ax = canvas(10.5, 3.6, 21, 7.2)
    box(ax, 0.2, 3, 2.6, 1.8, "マスター", PALE_O, ORANGE)
    for i, st in enumerate((1001, 1002, 1003, 1004)):
        d = m.read("FPRD", st, 0x0300, 12)[0]
        x = 4.4 + i * 4.3
        hot = d[0] > 0
        box(ax, x, 3, 2.9, 1.8, str(st), PALE_O if hot else PALE, ORANGE if hot else BLUE)
        ax.text(x + 1.45, 1.9, f"CRC {d[0]}\nFWD {d[8]}", ha="center", va="center", fontsize=11, color=ORANGE if hot else "black", linespacing=1.4)
        arrow(ax, (x - (1.6 if i == 0 else 1.4), 3.9), (x, 3.9), color=ORANGE if hot else GRAY)
        if hot:
            ax.text(x - 0.7, 5.5, "ここが怪しい", ha="center", fontsize=11, color=ORANGE)
            arrow(ax, (x - 0.7, 5.2), (x - 0.7, 4.2), color=ORANGE)
    ax.text(10.5, 0.5, "最初に見つけた局だけ CRC が増える。後ろの局は「もう壊れていた」と FWD で数える", ha="center", fontsize=11)
    save(fig, "debug/noise.png")


def dc_drift():
    import labs
    fig, axes = plt.subplots(1, 2, figsize=(11, 3.6))
    for ax, corrected, title in zip(axes, (False, True), ("補正なし", "10 ms ごとに FRMW で補正")):
        rows = labs.drift(corrected)
        for k, (name, color) in enumerate((("局 1002 (+30 ppm)", BLUE), ("局 1003 (−20 ppm)", GRAY), ("局 1004 (+50 ppm)", ORANGE))):
            ax.plot([r[0] for r in rows], [r[1][k] for r in rows], color=color, label=name, lw=2)
        ax.set_title(title, fontsize=12); ax.set_xlabel("時間 [s]"); ax.set_ylabel("基準とのずれ [µs]")
        ax.grid(alpha=0.3); ax.spines[["top", "right"]].set_visible(False)
    axes[1].set_ylim(-1.5, 1.5)
    axes[0].legend(frameon=False, fontsize=9)
    fig.tight_layout()
    save(fig, "dc/drift.png")


def dc_timing():
    fig, axes = plt.subplots(2, 1, figsize=(10.5, 4.8))
    for ax, title, starts in zip(axes, ("余裕がある: フレームは必ず SYNC0 の前に届く", "余裕がない: 周期 3 が遅れ、SYNC0 に間に合わない"),
                                 ((0.05, 1.12, 2.03, 3.10), (0.45, 1.52, 2.80, 3.50))):
        ax.set_xlim(-0.15, 4.15); ax.set_ylim(0, 2.4); ax.axis("off")
        ax.set_title(title, fontsize=11.5, loc="left")
        ax.text(-0.15, 1.6, "フレーム", fontsize=9.5, va="center", ha="right"); ax.text(-0.15, 0.6, "SYNC0", fontsize=9.5, va="center", ha="right")
        for k in range(5):
            ax.axvline(k, color=GRAY, lw=0.8, ls=":")
        for k, s in enumerate(starts):
            late = s + 0.2 > k + 0.75
            ax.add_patch(plt.Rectangle((s, 1.3), 0.2, 0.6, fc=ORANGE if late else BLUE))
            ax.text(s + 0.1, 2.08, str(k + 1), ha="center", fontsize=9.5)
            ax.plot([k + 0.75] * 2, [0.25, 1.0], color=ORANGE if late else "black", lw=2.5)
            if late:
                ax.text(k + 0.78, 0.6, "前回の値を\nもう一度使う", fontsize=9, color=ORANGE, va="center")
        ax.plot([-0.1, 4.1], [0.25, 0.25], color="black", lw=0.8)
    fig.tight_layout()
    save(fig, "dc/timing.png")


def cia402():
    fig, ax = canvas(10.5, 7, 21, 14)
    names = [("Not ready to switch on", 12.2), ("Switch on disabled\nxxxx xxxx x1xx 0000", 9.7), ("Ready to switch on\nxxxx xxxx x01x 0001", 7.0),
             ("Switched on\nxxxx xxxx x01x 0011", 4.3), ("Operation enabled\nxxxx xxxx x01x 0111", 1.6)]
    for t, y in names:
        box(ax, 7, y, 6, 1.5, t, BLUE if "enabled" in t else PALE, BLUE, 10, "white" if "enabled" in t else "black")
    arrow(ax, (10, 12.2), (10, 11.2), "自動", dx=0.7, dy=0)
    for y, t in ((9.7, "0x0006 Shutdown"), (7.0, "0x0007 Switch on"), (4.3, "0x000F Enable operation")):
        arrow(ax, (9, y), (9, y - 1.2), color=BLUE)
        ax.text(8.8, y - 0.6, t, ha="right", va="center", fontsize=9.5, color=BLUE)
        arrow(ax, (11.4, y - 1.2), (11.4, y), color=GRAY)
    ax.text(11.6, 9.1, "0x0000", fontsize=9, color=GRAY, va="center"); ax.text(11.6, 6.4, "0x0006", fontsize=9, color=GRAY, va="center"); ax.text(11.6, 3.7, "0x0007", fontsize=9, color=GRAY, va="center")
    box(ax, 15.5, 4.3, 5.2, 1.5, "Fault\nxxxx xxxx x0xx 1000", PALE_O, ORANGE, 10)
    box(ax, 0.2, 1.6, 5.2, 1.5, "Quick stop active\nxxxx xxxx x00x 0111", "white", GRAY, 10)
    arrow(ax, (7, 2.3), (5.4, 2.3), "0x0002", dy=0.35)
    arrow(ax, (13, 2.3), (17.5, 4.3), "異常", ORANGE, dx=0.9, dy=-0.2)
    ax.plot([18.1, 18.1], [5.8, 10.4], color=ORANGE, lw=1.8)
    arrow(ax, (18.1, 10.4), (13, 10.4), color=ORANGE)
    ax.text(17.2, 10.8, "0x0080 Fault reset(0 → 1 の変化)", ha="center", fontsize=9.5, color=ORANGE)
    ax.text(10.5, 0.6, "箱の中の 2 段目は statusword (0x6041)。x は見なくてよいビット", ha="center", fontsize=10.5)
    save(fig, "cia402/state-machine.png")


if __name__ == "__main__":
    for f in (ring, frame, esm, fmmu, syncmanager, layers, flow, noise, dc_drift, dc_timing, cia402):
        f()
