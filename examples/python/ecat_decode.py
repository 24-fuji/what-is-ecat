#!/usr/bin/env python3
"""EtherCAT の通信を読みやすく表示する。Wireshark がないときや、流れを文字で追うときに使う。

  python3 ecat_decode.py capture.pcap            全部のフレーム
  python3 ecat_decode.py capture.pcap --limit 20 最初の 20 フレーム
  python3 ecat_decode.py capture.pcap --returned 戻ってきたフレームだけ
  python3 ecat_decode.py capture.pcap --errors   気になるデータグラムだけ (下の suspicious を参照)
  python3 ecat_decode.py --hex "ff ff ... 00"    16 進数の 1 フレーム

読めるのは従来の pcap 形式。pcapng は editcap -F pcap in.pcapng out.pcap で変換する。
"""
import argparse
import os
import struct
import sys

from ecat import AL_CODE, state_name, unpack_frame


def read_pcap(path):
    with open(path, "rb") as f:
        head = f.read(24)
        magic = head[:4]
        orders = {b"\xd4\xc3\xb2\xa1": ("<", 1e-6), b"\xa1\xb2\xc3\xd4": (">", 1e-6),
                  b"\x4d\x3c\xb2\xa1": ("<", 1e-9), b"\xa1\xb2\x3c\x4d": (">", 1e-9)}
        if magic not in orders:
            sys.exit("pcap 形式ではない。pcapng なら editcap -F pcap で変換する")
        order, unit = orders[magic]
        if struct.unpack(order + "I", head[20:24])[0] & 0xFFFF != 1:
            sys.exit("Ethernet のキャプチャーではない")
        while len(record := f.read(16)) == 16:
            sec, frac, size, _ = struct.unpack(order + "IIII", record)
            yield sec + frac * unit, f.read(size)


def explain(d):
    """AL Status など、意味が決まっている値を言葉にする。"""
    notes = []
    if d.name in ("LRD", "LWR", "LRW") or not d.wkc:
        return ""
    end = d.ado + len(d.data)
    if d.ado == 0x0120 and len(d.data) >= 2:
        notes.append("要求: " + state_name(d.data[0]).replace("+ERR", " + エラーの確認"))
    if d.ado <= 0x0130 < end:
        value = d.data[0x0130 - d.ado]
        notes.append(("全台の OR: 0x%02X" % value) if d.name == "BRD" else "状態: " + state_name(value))
    if d.ado <= 0x0134 and end >= 0x0136 and d.name != "BRD":
        code = struct.unpack_from("<H", d.data, 0x0134 - d.ado)[0]
        if code:
            notes.append(f"AL Status Code 0x{code:04X} {AL_CODE.get(code, '')}")
    return "  <- " + "、".join(notes) if notes else ""


def suspicious(d):
    """戻ってきたのに WKC が 0 か、AL Status にエラーが立っている。"""
    al_error = (d.name in ("APRD", "FPRD") and d.wkc and d.ado <= 0x0130 < d.ado + len(d.data)
                and d.data[0x0130 - d.ado] & 0x10)
    return (d.wkc == 0 and d.name != "NOP") or al_error


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("pcap", nargs="?")
    ap.add_argument("--hex")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--returned", action="store_true")
    ap.add_argument("--errors", action="store_true")
    args = ap.parse_args()
    if args.hex:
        records = [(0.0, bytes.fromhex(args.hex))]
    elif args.pcap:
        records = read_pcap(args.pcap)
    else:
        ap.error("pcap ファイルか --hex を指定する")
    start, shown = None, 0
    for number, (t, frame) in enumerate(records, 1):
        start = t if start is None else start
        try:
            datagrams = unpack_frame(frame)
        except (ValueError, struct.error) as e:
            print(f"#{number} {(t - start) * 1e3:10.3f} ms  壊れたフレーム: {e}")
            continue
        if datagrams is None:
            continue
        # 最初の ESC が送信元 MAC の 0x02 のビットを立てる。最初から立っている MAC では区別できない
        returned = bool(frame[6] & 0x02)
        if (args.returned or args.errors) and not returned:
            continue
        picked = [d for d in datagrams if not args.errors or suspicious(d)]
        if not picked:
            continue
        print(f"#{number} {(t - start) * 1e3:10.3f} ms  {'戻り' if returned else '送信'}")
        for d in picked:
            print(f"    {d}{explain(d) if returned else ''}")
        shown += 1
        if args.limit and shown >= args.limit:
            break


if __name__ == "__main__":
    try:
        main()
    except BrokenPipeError:  # head などが先に閉じた
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
