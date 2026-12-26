#!/usr/bin/env python3
"""故障当てクイズ。壊れた仮想の装置を、対話しながら調べる。

  python3 quiz.py 1       問題 1〜6 を始める (解答は docs/debug/exercises.md)
  python3 quiz.py 1 --report   状態を一通り表示して終わる

使える命令:
  status()          全台の状態と AL Status Code
  counters()        エラーカウンター
  links()           DL Status (どのポートがつながっているか)
  run(n)            LRW を n 周期送り、WKC の内訳を数える
  sdo(index, sub)   ドライブの SDO を読む
  m, bus            Master と Bus の本体 (bus の中を見るのは答え合わせのとき)
"""
import code
import collections
import struct
import sys

import labs
from ecat import Master, SdoAbort, Timeout
from ecat_sim import Bus

STATIONS = (1001, labs.DI, labs.DO, labs.DRIVE)


def case1(bus, m):
    labs.go_op(bus, m)
    bus.unplug(2)
    return "昨日まで動いていた。今朝から WKC が足りない。"


def case2(bus, m):
    labs.go_op(bus, m)
    labs.cycle(m)
    bus.sleep(0.3)
    return "アプリケーションが一瞬固まった後、出力が効かなくなった。WKC は正常に見える。"


def case3(bus, m):
    labs.configure(m)
    m.sdo_download(labs.DRIVE, 0x1C12, 0, b"\0")
    m.sdo_download(labs.DRIVE, 0x1600, 0, b"\x02")
    m.sdo_download(labs.DRIVE, 0x1C12, 0, b"\1")
    for s in STATIONS:
        m.request(s, "SAFEOP")
    return "ドライブだけ SAFEOP に上がらない。PDO の設定を変えた人がいるらしい。"


def case4(bus, m):
    labs.go_op(bus, m)
    bus.noise = (1, 0.03)
    return "普段は動くが、モーターを回すとときどき周期が抜ける。"


def case5(bus, m):
    labs.go_op(bus, m)
    for control in (0x06, 0x07, 0x0F):
        labs.cycle(m, control, 1000)
        bus.sleep(0.001)
    labs.cycle(m, 0x0F, 0)
    labs.cycle(m, 0x0F, 900000)
    labs.cycle(m, 0x0F, 1000)
    return "全台 OP で WKC も正しい。それなのに軸が動かない。"


def case6(bus, m):
    labs.go_op(bus, m)
    bus.unplug(2)
    bus.replug(power_cycled=True)
    return "ドライブの非常停止を解除した後、台数は 4 に戻ったのに、WKC が戻らない。"


CASES = [case1, case2, case3, case4, case5, case6]


def main():
    if len(sys.argv) < 2 or not sys.argv[1].isdigit() or not 1 <= int(sys.argv[1]) <= len(CASES):
        sys.exit(__doc__)
    bus = Bus()
    m = Master(bus)
    text = CASES[int(sys.argv[1]) - 1](bus, m)

    def status():
        print("  BRD で数えた台数:", m.read("BRD", 0, 0, 1)[1])
        for s in STATIONS:
            labs.show(m, s)

    def counters():
        print("  局    CRC PHY FWD Lost(ポート 0,1) WD")
        for s in STATIONS:
            d, wkc = m.read("FPRD", s, 0x0300, 20)
            wd = m.read("FPRD", s, 0x0442, 1)[0][0]
            print(f"  {s}  {d[0]:3} {d[1]:3} {d[8]:3}  {d[16]:3} {d[17]:3}          {wd:3}" if wkc else f"  {s}  返事なし")

    def links():
        for s in STATIONS:
            d, wkc = m.read("FPRD", s, 0x0110, 2)
            value = struct.unpack("<H", d)[0]
            up = [p for p in range(4) if value & 1 << 9 + 2 * p]
            print(f"  {s}: DL Status 0x{value:04X}  通信中のポート {up}" if wkc else f"  {s}: 返事なし")

    def run(n=100):
        seen = collections.Counter()
        last = None
        for _ in range(n):
            try:
                last = labs.cycle(m, 0x0F, 1000)
                seen[f"WKC={last[0]}"] += 1
            except Timeout:
                seen["タイムアウト"] += 1
            bus.sleep(0.001)
        print("  ", dict(seen), f"期待値 {labs.EXPECTED}")
        if last:
            print(f"   最後の周期: statusword 0x{last[1]:04X}  位置 {last[2]}  DI 0x{last[3]:02X}")

    def sdo(index, sub=0):
        try:
            print(f"   0x{index:04X}:{sub:02X} =", m.sdo_upload(labs.DRIVE, index, sub)[::-1].hex())
        except (SdoAbort, Timeout, RuntimeError) as e:
            print("  ", e)

    print("状況:", text)
    if "--report" in sys.argv:
        for f in (status, links, run, counters):
            print(f"{f.__name__}():")
            f()
        return
    code.interact(banner="help は python3 quiz.py で表示。終わるときは Ctrl-D", exitmsg="",
                  local=dict(status=status, counters=counters, links=links, run=run, sdo=sdo, m=m, bus=bus))


if __name__ == "__main__":
    main()
