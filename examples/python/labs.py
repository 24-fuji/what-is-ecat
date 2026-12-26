#!/usr/bin/env python3
"""実験集。実機も root も要らない。各実験の読み方は docs/debug/labs.md にある。

  python3 labs.py          一覧
  python3 labs.py 5        実験 5 を実行
  python3 labs.py all      全部を実行
"""
import struct
import sys

from ecat import AL_CODE, Datagram, Master, SdoAbort, Timeout, pack_frame, state_name
from ecat_sim import Bus

DI, DO, DRIVE = 1002, 1003, 1004
# 論理アドレスの割り当て: 出力 DO 1 + ドライブ 8、入力 DI 1 + ドライブ 8
OUT, IN, SIZE = 0x0000, 0x0009, 18
EXPECTED = 6
LABS = {}


def lab(number, title):
    def register(f):
        LABS[number] = (title, f)
        return f
    return register


def show(m, station, label=""):
    status, code = m.al_status(station)
    if status is None:
        print(f"  {station}: 返事なし (WKC=0)  {label}")
    else:
        print(f"  {station}: {state_name(status):10} AL Status Code 0x{code:04X} {AL_CODE.get(code, '')}  {label}")


def configure(m):
    """全台を SAFEOP の手前 (PREOP で設定済み) まで進める。"""
    m.scan()
    m.set_sm(DRIVE, 0, 0x1000, 128, 0x26)
    m.set_sm(DRIVE, 1, 0x1080, 128, 0x22)
    for station in (1001, DI, DO, DRIVE):
        m.request(station, "PREOP")
    m.set_sm(DI, 0, 0x1000, 1, 0x00)
    m.set_sm(DO, 0, 0x0F00, 1, 0x44)
    m.set_sm(DRIVE, 2, 0x1100, 8, 0x64)
    m.set_sm(DRIVE, 3, 0x1180, 8, 0x20)
    m.set_fmmu(DO, 0, OUT, 1, 0x0F00, 2)
    m.set_fmmu(DRIVE, 0, OUT + 1, 8, 0x1100, 2)
    m.set_fmmu(DI, 0, IN, 1, 0x1000, 1)
    m.set_fmmu(DRIVE, 1, IN + 1, 8, 0x1180, 1)


def cycle(m, control=0, target=0, do=0, mode=8):
    """1 周期分の LRW。(WKC, statusword, 現在位置, DI) を返す。"""
    image = struct.pack("<BHiBx", do, control, target, mode) + bytes(9)
    d = m.send(Datagram("LRW", data=image, logical=OUT))[0]
    di, status, position, _ = struct.unpack_from("<BHiB", d.data, IN)
    return d.wkc, status, position, di


def go_op(bus, m):
    configure(m)
    for state in ("SAFEOP", "OP"):
        for station in (1001, DI, DO, DRIVE):
            m.request(station, state)
            cycle(m)
    bus.sleep(0.001)


@lab(1, "フレームの中身を見る")
def frame(bus, m):
    raw = pack_frame([Datagram("BRD", 0, 0x0130, bytes(2))])
    print("  送ったフレーム:", raw.hex(" "))
    back = bus(raw)
    print("  戻ったフレーム:", back.hex(" "))
    print("  違うバイトの位置:", [i for i, (a, b) in enumerate(zip(raw, back)) if a != b])


@lab(2, "WKC を数える")
def wkc(bus, m):
    go_op(bus, m)
    zeros = bytes(SIZE)
    for name in ("LRW", "LRD", "LWR"):
        print(f"  {name}: WKC = {m.send(Datagram(name, data=zeros, logical=0))[0].wkc}")
    print(f"  存在しない局 1099 を読む: WKC = {m.read('FPRD', 1099, 0x0130, 2)[1]}")
    m.write("FPWR", DRIVE, 0x0610, bytes(16))
    print(f"  ドライブの入力の FMMU を外した LRW: WKC = {cycle(m)[0]} (期待値 {EXPECTED})")
    bus.loss = 1.0
    try:
        cycle(m)
    except Timeout as e:
        print(f"  全部のフレームが消える: 例外 Timeout ({e})。WKC は存在しない")


@lab(3, "起動の失敗を読む")
def startup(bus, m):
    m.scan()
    m.request(DRIVE, "OP")
    show(m, DRIVE, "INIT から OP へ飛ばした")
    m.request(DRIVE, "PREOP")
    show(m, DRIVE, "ACK なしで PREOP を要求した (無視される)")
    m.request(DRIVE, "PREOP", ack=True)
    show(m, DRIVE, "ACK 付き。今度はメールボックスの SM が未設定")
    m.set_sm(DRIVE, 0, 0x1000, 128, 0x26)
    m.set_sm(DRIVE, 1, 0x1080, 128, 0x22)
    m.request(DRIVE, "PREOP", ack=True)
    show(m, DRIVE, "SM0 と SM1 を設定した")
    m.set_sm(DRIVE, 2, 0x1100, 6, 0x64)
    m.request(DRIVE, "SAFEOP")
    show(m, DRIVE, "SM2 の長さを 6 にした (正しくは 8)")
    m.set_sm(DRIVE, 2, 0x1100, 8, 0x64)
    m.set_sm(DRIVE, 3, 0x1180, 8, 0x20)
    m.request(DRIVE, "SAFEOP", ack=True)
    show(m, DRIVE, "SM2 と SM3 を直した")


@lab(4, "SDO と PDO マッピング")
def sdo(bus, m):
    def attempt(label, f):
        try:
            result = f()
            print(f"  {label}: {'OK' if result is None else result.hex(' ')}")
        except (SdoAbort, RuntimeError, Timeout) as e:
            print(f"  {label}: {e}")
    m.scan()
    attempt("INIT で SDO を読む", lambda: m.sdo_upload(DRIVE, 0x1018, 1))
    configure(m)
    attempt("0x1018:01 (ベンダー ID)", lambda: m.sdo_upload(DRIVE, 0x1018, 1))
    print("  0x1008:00 (名前):", m.sdo_upload(DRIVE, 0x1008, 0).decode())
    attempt("存在しない 0x5000", lambda: m.sdo_upload(DRIVE, 0x5000, 0))
    attempt("存在しない 0x1018:09", lambda: m.sdo_upload(DRIVE, 0x1018, 9))
    attempt("読むだけの 0x6041 に書く", lambda: m.sdo_download(DRIVE, 0x6041, 0, b"\0\0"))
    attempt("1 バイトの 0x6060 に 2 バイト書く", lambda: m.sdo_download(DRIVE, 0x6060, 0, b"\x08\0"))
    print("  --- RxPDO に 0x60FF (目標速度) を足す ---")
    put = lambda i, s, v, f: m.sdo_download(DRIVE, i, s, struct.pack(f, v))
    put(0x1C12, 0, 0, "<B")
    put(0x1600, 0, 0, "<B")
    put(0x1600, 5, 0x60FF0020, "<I")
    put(0x1600, 0, 5, "<B")
    put(0x1C12, 0, 1, "<B")
    m.request(DRIVE, "SAFEOP")
    show(m, DRIVE, "PDO は 12 バイトになったが、SM2 は 8 のまま")
    m.set_sm(DRIVE, 2, 0x1100, 12, 0x64)
    m.request(DRIVE, "SAFEOP", ack=True)
    show(m, DRIVE, "SM2 を 12 にした")
    attempt("SAFEOP でマッピングを変える", lambda: put(0x1C12, 0, 0, "<B"))


@lab(5, "ウォッチドッグ")
def watchdog(bus, m):
    go_op(bus, m)
    for gap in (0.05, 0.09, 0.15):
        cycle(m)
        bus.sleep(gap)
        show(m, DRIVE, f"出力を {gap * 1000:.0f} ms 送らなかった")
    print("  0x0442 (ウォッチドッグの回数):", m.read("FPRD", DRIVE, 0x0442, 1)[0][0])
    print(f"  LRW の WKC = {cycle(m)[0]} (SAFEOP に落ちても、この仮想スレーブでは減らない)")
    m.request(DRIVE, "SAFEOP", ack=True)
    show(m, DRIVE, "確認 (ACK) した")
    m.request(DRIVE, "OP")
    show(m, DRIVE, "OP を要求した")
    show(m, DO, "DO も同時に落ちていた")


@lab(6, "断線の場所を探す")
def cable(bus, m):
    go_op(bus, m)
    print("  正常: WKC =", cycle(m)[0], " 台数 =", m.read("BRD", 0, 0, 1)[1])
    bus.unplug(1)
    print("  断線: WKC =", cycle(m)[0], " 台数 =", m.read("BRD", 0, 0, 1)[1])
    for station in (1001, DI, DO, DRIVE):
        data, wkc = m.read("FPRD", station, 0x0110, 2)
        if wkc:
            value = struct.unpack("<H", data)[0]
            links = "".join(str(p) if value & 1 << 9 + 2 * p else "-" for p in range(4))
            lost = m.read("FPRD", station, 0x0310, 4)[0].hex(" ")
            print(f"  {station}: DL Status 0x{value:04X}  通信中のポート {links}  Lost Link {lost}")
        else:
            print(f"  {station}: 返事なし")
    bus.sleep(0.15)
    bus.replug()
    print("  ケーブルを戻した。台数 =", m.read("BRD", 0, 0, 1)[1])
    for station in (DO, DRIVE):
        show(m, station)
    bus.unplug(1)
    bus.replug(power_cycled=True)
    print("  電源ごと切れて戻った。台数 =", m.read("BRD", 0, 0, 1)[1])
    for station in (DO, DRIVE):
        show(m, station, "局アドレスが消えたので、番号で呼べない")
    data, wkc = m.read("APRD", -2, 0x0010, 2)
    print(f"  位置 2 の局アドレス: {struct.unpack('<H', data)[0]} (WKC={wkc})")


@lab(7, "ノイズの場所を探す")
def noise(bus, m):
    go_op(bus, m)
    bus.noise = (2, 0.05)
    lost = 0
    for _ in range(1000):
        try:
            cycle(m)
        except Timeout:
            lost += 1
        bus.sleep(0.001)
    print(f"  1000 周期のうち、戻らなかったフレーム: {lost}")
    bus.noise = None
    print("  局    CRC PHY FWD (ポート 0)")
    for station in (1001, DI, DO, DRIVE):
        data = m.read("FPRD", station, 0x0300, 12)[0]
        print(f"  {station}  {data[0]:3} {data[1]:3} {data[8]:3}")


@lab(8, "ドライブを動かす")
def drive(bus, m):
    go_op(bus, m)
    position = cycle(m)[2]

    def step(control, target, label):
        for _ in range(3):
            result = cycle(m, control, target)
            bus.sleep(0.001)
        _, status, now, _ = result
        print(f"  control 0x{control:04X} -> status 0x{status:04X} 位置 {now:6}  {label}")
        return now
    step(0x0000, position, "Switch on disabled")
    step(0x000F, position, "いきなり 0x0F: 進まない")
    step(0x0006, position, "Ready to switch on")
    step(0x0007, position, "Switched on")
    step(0x000F, position, "Operation enabled")
    for i in range(1, 4):
        position = step(0x000F, position + 100, "目標を 100 ずつ動かす")
    step(0x000F, 0x100000, "目標を急に飛ばした: Fault")
    print("  0x603F (エラーコード): 0x%04X" % struct.unpack("<H", m.sdo_upload(DRIVE, 0x603F, 0))[0])
    step(0x0006, position, "0x06 に戻しても Fault のまま")
    step(0x0080, position, "Fault reset (ビット 7 の立ち上がり)")


def drift(corrected, seconds=3.0, step=0.01):
    """局 1 を基準にした、各局の時計のずれ (us) を記録する。"""
    bus = Bus("coupler,di,do,drive")
    m = Master(bus)
    m.scan()
    for slave, ppm in zip(bus.slaves, (0, 30, -20, 50)):
        slave.drift = ppm
    rows, t = [], 0.0
    while t < seconds:
        bus.time += step
        t += step
        if corrected:
            m.send(Datagram("FRMW", 1001, 0x0910, bytes(8)))
        base = bus.slaves[0].system_time()
        rows.append((t, [(s.system_time() - base) / 1000 for s in bus.slaves[1:]]))
    return rows


@lab(9, "時計のずれと FRMW")
def dc(bus, m):
    for corrected in (False, True):
        rows = drift(corrected)
        worst = max(abs(v) for v in rows[-1][1])
        print(f"  3 秒後のずれ (FRMW {'あり' if corrected else 'なし'}): "
              + ", ".join(f"{v:+.2f} us" for v in rows[-1][1]) + f"  最大 {worst:.2f} us")


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        for number, (title, _) in LABS.items():
            print(f"  {number}: {title}")
        return
    try:
        numbers = list(LABS) if sys.argv[1] == "all" else [int(sys.argv[1])]
        [LABS[n] for n in numbers]
    except (ValueError, KeyError):
        sys.exit(f"1〜{len(LABS)} か all を指定する")
    for n in numbers:
        title, f = LABS[n]
        print(f"== 実験 {n}: {title} ==")
        bus = Bus()
        f(bus, Master(bus))


if __name__ == "__main__":
    main()
