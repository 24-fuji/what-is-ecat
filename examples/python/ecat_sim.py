#!/usr/bin/env python3
"""勉強用の仮想 EtherCAT スレーブ。実機なしで、正常な動きと不具合を観察する。

  ライブラリーとして使う:   from ecat_sim import Bus; bus = Bus("coupler,di,do,drive")
  NIC につなぐ (root):      python3 ecat_sim.py --iface veth1 --slaves coupler,di,do,drive

本物の ESC の一部だけを真似ている。時間の正確さは再現しない。違いは docs/debug/labs.md を参照。
"""
import argparse
import random
import struct
import sys
import time

from ecat import AL_CODE, pack_frame, state_name, unpack_frame

INIT, PREOP, BOOT, SAFEOP, OP = 1, 2, 3, 4, 8
VENDOR = 0xFFFFEEEE  # 架空のベンダー ID


def crc8(data):
    crc = 0xFF
    for byte in data:
        crc ^= byte
        for _ in range(8):
            crc = (crc << 1 ^ 0x07 if crc & 0x80 else crc << 1) & 0xFF
    return crc


class Slave:
    name, product, mailbox, coe = "SIM-COUPLER", 0x0001, False, False
    sms = []           # (開始, 長さ, 制御, 種類) 種類: 1=MbxOut 2=MbxIn 3=出力 4=入力
    out_sm = in_sm = None
    rx_pdo, tx_pdo = [], []   # (index, sub, bit 数)

    def __init__(self, bus):
        self.bus, self.drift = bus, 0.0
        self.faults = set()
        self.eeprom = self.build_sii()
        self.power_on()

    def power_on(self):
        m = self.mem = bytearray(0x10000)
        m[0x0000:0x0009] = bytes([0x11, 0, 2, 0, 8, 8, 8, 0x0F, 0x0C])  # FMMU 8、SM 8、RAM 8 KB、DC あり
        m[0x0130] = INIT
        struct.pack_into("<H", m, 0x0400, 0x09C2)  # 100 us
        struct.pack_into("<H", m, 0x0410, 1000)
        struct.pack_into("<H", m, 0x0420, 1000)    # 100 us x 1000 = 100 ms
        m[0x0440] = 1
        self.last_output = None
        self.mbx_full = {}
        self.reply = None

    # ---- SII (EEPROM) ----
    def build_sii(self):
        w = bytearray(128)
        struct.pack_into("<IIII", w, 16, VENDOR, self.product, 0x00010000, 1)
        if self.mailbox:
            struct.pack_into("<HHHHH", w, 0x18 * 2, 0x1000, 128, 0x1080, 128, 0x0004)
        struct.pack_into("<HH", w, 0x3E * 2, 15, 1)
        w[14] = crc8(w[:14])
        name = self.name.encode()
        cats = [(10, bytes([1, len(name)]) + name)]
        general = bytearray(32)
        general[0:4] = bytes([0, 0, 0, 1])
        general[5] = 0x01 if self.coe else 0
        cats.append((30, bytes(general)))
        if self.sms:
            kinds = {1: None, 2: None, 3: 1, 4: 2}
            cats.append((40, bytes(kinds[s[3]] for s in self.sms if kinds[s[3]])))
            cats.append((41, b"".join(struct.pack("<HHBBBB", *s[:3], 0, 1, s[3]) for s in self.sms)))
        for cat, index, sm, pdo in ((50, 0x1A00, self.in_sm, self.tx_pdo), (51, 0x1600, self.out_sm, self.rx_pdo)):
            if pdo:
                body = struct.pack("<HBBBBH", index, len(pdo), sm, 0, 0, 0)
                body += b"".join(struct.pack("<HBBBBH", i, s, 0, 0, bits, 0) for i, s, bits in pdo)
                cats.append((cat, body))
        for number, body in cats:
            body += b"\xff" * (len(body) % 2)
            w += struct.pack("<HH", number, len(body) // 2) + body
        return bytes(w) + b"\xff" * 64

    # ---- ECAT 側 (フレーム) からのアクセス ----
    def sm(self, n):
        start, length, ctrl, _, active, _ = struct.unpack_from("<HHBBBB", self.mem, 0x0800 + 8 * n)
        return start, length, ctrl, active & 1

    def access(self, addr, size, write):
        """SM が許すかを調べる。戻り値は (許可, 触った SM)。"""
        touched = []
        for n in range(8):
            start, length, ctrl, active = self.sm(n)
            if not active or not length or addr >= start + length or addr + size <= start:
                continue
            if n in (self.out_sm, self.in_sm) and self.state not in (SAFEOP, OP):
                return False, []  # 装置のプログラムが、プロセスデータの SM を閉じている
            is_write_sm = (ctrl >> 2) & 3 == 1
            if is_write_sm != write:
                return False, []
            if ctrl & 3 == 2:  # メールボックス: 先頭から、空いているとき (読むなら満杯のとき) だけ
                if addr != start or self.mbx_full.get(n, False) == write:
                    return False, []
            touched.append(n)
        return True, touched

    def read(self, addr, size):
        ok, touched = self.access(addr, size, False)
        if not ok:
            return None
        self.before_read(addr, size)
        data = bytes(self.mem[addr:addr + size])
        for n in touched:
            start, length, ctrl, _ = self.sm(n)
            if ctrl & 3 == 2 and addr + size >= start + length:
                self.set_full(n, False)
                self.pump_mailbox()
        return data

    def write(self, addr, data):
        ok, touched = self.access(addr, len(data), True)
        if not ok:
            return False
        read_only = lambda a: a < 0x10 or 0x110 <= a < 0x120 or 0x130 <= a < 0x140
        for i, byte in enumerate(data):
            if not read_only(addr + i):
                self.mem[addr + i] = byte
        self.after_write(addr, bytes(data))
        for n in touched:
            start, length, ctrl, _ = self.sm(n)
            if ctrl & 3 == 2 and addr + len(data) >= start + length:
                self.set_full(n, True)
                self.on_mailbox(bytes(self.mem[start:start + length]))
                self.set_full(n, False)
                self.pump_mailbox()
            elif n == self.out_sm:
                self.last_output = self.bus.now()
        return True

    def set_full(self, n, full):
        self.mbx_full[n] = full
        self.mem[0x0805 + 8 * n] = 0x08 if full else 0

    def local_time(self):
        return int(self.bus.now() * 1e9 * (1 + self.drift * 1e-6)) & (2**64 - 1)

    def system_time(self):
        return (self.local_time() + struct.unpack_from("<Q", self.mem, 0x0920)[0]) & (2**64 - 1)

    def before_read(self, addr, size):
        if addr < 0x0918 and addr + size > 0x0910:
            struct.pack_into("<Q", self.mem, 0x0910, self.system_time())

    def after_write(self, addr, data):
        end = addr + len(data)
        hit = lambda reg: addr <= reg < end
        if hit(0x0120):
            self.al_control(self.mem[0x0120])
        if 0x0300 <= addr < 0x0314:  # どこかに書くと消える
            self.mem[0x0300:0x0314] = bytes(20)
        if hit(0x0442):
            self.mem[0x0442:0x0444] = bytes(2)
        if hit(0x0502):
            command, word = struct.unpack_from("<HI", self.mem, 0x0502)
            if (command >> 8) & 7 == 1:
                chunk = self.eeprom[word * 2:word * 2 + 4].ljust(4, b"\xff")
                self.mem[0x0508:0x050C] = chunk
            struct.pack_into("<H", self.mem, 0x0502, 0)
        if hit(0x0900):
            t = self.local_time() & 0xFFFFFFFF
            struct.pack_into("<I", self.mem, 0x0900, t)
            struct.pack_into("<I", self.mem, 0x0904, t + 1000 * (self.bus.alive() - 1 - self.bus.slaves.index(self)) & 0xFFFFFFFF)
        if addr == 0x0910 and len(data) >= 4:  # 基準の時刻が届いた。ずれの半分を直す (本物とは違う簡単な制御)
            reference = struct.unpack_from("<I", data)[0]
            diff = (self.system_time() - reference + 2**31) % 2**32 - 2**31
            struct.pack_into("<I", self.mem, 0x092C, abs(diff) | (0x80000000 if diff < 0 else 0))
            offset = struct.unpack_from("<Q", self.mem, 0x0920)[0]
            struct.pack_into("<Q", self.mem, 0x0920, (offset - diff // 2) & (2**64 - 1))

    # ---- 状態機械 ----
    @property
    def state(self):
        return self.mem[0x0130] & 0x0F

    def set_state(self, state, code=0):
        self.mem[0x0130] = state | (0x10 if code else 0)
        struct.pack_into("<H", self.mem, 0x0134, code)
        self.bus.log(f"{self.name}: {state_name(self.mem[0x0130])}"
                     + (f" 0x{code:04X} {AL_CODE.get(code, '')}" if code else ""))

    def al_control(self, value):
        want, now = value & 0x0F, self.state
        if self.mem[0x0130] & 0x10:
            if not value & 0x10:
                return  # 確認 (ACK) されるまで、要求を受け付けない
            self.set_state(now)
        if want == now:
            return
        if want not in (INIT, PREOP, BOOT, SAFEOP, OP):
            return self.set_state(now, 0x0012)
        if want == BOOT:
            return self.set_state(now, 0x0013)
        if want > now and (now, want) not in ((INIT, PREOP), (PREOP, SAFEOP), (SAFEOP, OP)):
            return self.set_state(now, 0x0011)
        code = self.check(want) if want > now else 0
        if code:
            return self.set_state(now, code)
        if want == OP:
            self.last_output = self.bus.now()
        self.set_state(want)

    def check(self, want):
        if want == PREOP and self.mailbox:
            for n in (0, 1):
                if self.sm(n)[:2] != self.sms[n][:2] or not self.sm(n)[3]:
                    return 0x0016
        if want == SAFEOP:
            for n, pdo, code in ((self.out_sm, self.rx_pdo, 0x001D), (self.in_sm, self.tx_pdo, 0x001E)):
                if n is not None:
                    _, length, _, active = self.sm(n)
                    if not active or length != self.pdo_bytes(pdo):
                        return code
            if "dc_required" in self.faults and not self.mem[0x0981] & 1:
                return 0x0030
        return 0

    @staticmethod
    def pdo_bytes(pdo):
        return (sum(bits for _, _, bits in pdo) + 7) // 8

    def poll(self):
        """フレームと関係なく進む仕事。ウォッチドッグと、装置のアプリケーション。"""
        if self.out_sm is not None and self.state == OP:
            divider, _, _ = struct.unpack_from("<H14sH", self.mem, 0x0400)
            ticks = struct.unpack_from("<H", self.mem, 0x0420)[0]
            limit = (divider + 2) * 40e-9 * ticks
            if limit and self.bus.now() - self.last_output > limit:
                self.mem[0x0440] = 0
                self.mem[0x0442] = min(255, self.mem[0x0442] + 1)
                self.set_state(SAFEOP, 0x001B)
                self.on_outputs_lost()
            else:
                self.mem[0x0440] = 1
        self.application()

    def outputs(self):
        start, length, _, _ = self.sm(self.out_sm)
        return bytes(self.mem[start:start + length])

    def set_inputs(self, data):
        start, length, _, active = self.sm(self.in_sm)
        if active and self.state in (SAFEOP, OP):
            self.mem[start:start + length] = data[:length].ljust(length, b"\0")

    def application(self): pass
    def on_outputs_lost(self): pass
    def on_mailbox(self, data): pass
    def pump_mailbox(self): pass


class DigitalIn(Slave):
    name, product = "SIM-DI8", 0x0002
    sms, in_sm = [(0x1000, 1, 0x00, 4)], 0
    tx_pdo = [(0x6000, i + 1, 1) for i in range(8)]
    value = 0b10100101

    def application(self):
        self.set_inputs(bytes([self.value]))


class DigitalOut(Slave):
    name, product, value = "SIM-DO8", 0x0003, 0
    sms, out_sm = [(0x0F00, 1, 0x44, 3)], 0
    rx_pdo = [(0x7000, i + 1, 1) for i in range(8)]

    def application(self):
        if self.state == OP:
            self.value = self.outputs()[0]

    def on_outputs_lost(self):
        self.value = 0


class Drive(Slave):
    """CiA 402 の CSP だけを持つ、簡単なサーボドライブ。"""
    name, product, mailbox, coe = "SIM-DRIVE", 0x0004, True, True
    sms = [(0x1000, 128, 0x26, 1), (0x1080, 128, 0x22, 2), (0x1100, 8, 0x64, 3), (0x1180, 8, 0x20, 4)]
    out_sm, in_sm = 2, 3
    MAPPABLE = {(0x6040, 0): 16, (0x607A, 0): 32, (0x6060, 0): 8, (0x6041, 0): 16, (0x6064, 0): 32,
                (0x6061, 0): 8, (0x603F, 0): 16, (0x60FF, 0): 32, (0x6071, 0): 16, (0x606C, 0): 32}

    def __init__(self, bus):
        self.rx_pdo = [(0x6040, 0, 16), (0x607A, 0, 32), (0x6060, 0, 8), (0x0000, 0, 8)]
        self.tx_pdo = [(0x6041, 0, 16), (0x6064, 0, 32), (0x6061, 0, 8), (0x0000, 0, 8)]
        super().__init__(bus)

    def power_on(self):
        super().power_on()
        self.power = "Switch on disabled"
        self.error, self.last_control = 0, 0
        self.queue = []
        u16, u32, i32 = "<H", "<I", "<i"
        self.od = {(0x1000, 0): (u32, 0x00020192, "ro"), (0x1008, 0): ("s", self.name.encode(), "ro"),
                   (0x1018, 0): ("<B", 4, "ro"), (0x1018, 1): (u32, VENDOR, "ro"), (0x1018, 2): (u32, 4, "ro"),
                   (0x1018, 3): (u32, 0x00010000, "ro"), (0x1018, 4): (u32, 1, "ro"),
                   (0x1C00, 0): ("<B", 4, "ro"), (0x1C00, 1): ("<B", 1, "ro"), (0x1C00, 2): ("<B", 2, "ro"),
                   (0x1C00, 3): ("<B", 3, "ro"), (0x1C00, 4): ("<B", 4, "ro"),
                   (0x1C12, 0): ("<B", 1, "pre"), (0x1C12, 1): (u16, 0x1600, "pre"),
                   (0x1C13, 0): ("<B", 1, "pre"), (0x1C13, 1): (u16, 0x1A00, "pre"),
                   (0x603F, 0): (u16, 0, "ro"), (0x6040, 0): (u16, 0, "rw"), (0x6041, 0): (u16, 0, "ro"),
                   (0x6060, 0): ("<b", 0, "rw"), (0x6061, 0): ("<b", 0, "ro"), (0x6064, 0): (i32, 1000, "ro"),
                   (0x6065, 0): (u32, 5000, "rw"), (0x606C, 0): (i32, 0, "ro"), (0x6071, 0): ("<h", 0, "rw"),
                   (0x607A, 0): (i32, 0, "rw"), (0x60FF, 0): (i32, 0, "rw"), (0x6502, 0): (u32, 0x80, "ro")}
        for base, pdo in ((0x1600, self.rx_pdo), (0x1A00, self.tx_pdo)):
            self.od[(base, 0)] = ("<B", len(pdo), "pre")
            for n in range(1, 9):
                entry = pdo[n - 1] if n <= len(pdo) else (0, 0, 0)
                self.od[(base, n)] = (u32, entry[0] << 16 | entry[1] << 8 | entry[2], "pre")

    def get(self, index, sub=0):
        return self.od[(index, sub)][1]

    def put(self, index, value, sub=0):
        kind, _, access = self.od[(index, sub)]
        self.od[(index, sub)] = (kind, value, access)

    def reload_mapping(self):
        def one(assign):
            if not self.get(assign):
                return []
            base = self.get(assign, 1)
            values = [self.get(base, n) for n in range(1, self.get(base) + 1)]
            return [(v >> 16, v >> 8 & 0xFF, v & 0xFF) for v in values]
        self.rx_pdo, self.tx_pdo = one(0x1C12), one(0x1C13)

    # ---- CoE ----
    def on_mailbox(self, data):
        size, _, _, kind = struct.unpack_from("<HHBB", data)
        body, count = data[6:6 + size], kind & 0xF0
        if "mailbox_silent" in self.faults:
            return
        if kind & 0x0F != 3 or len(body) < 10:
            return self.queue.append(struct.pack("<HHBBHH", 4, 0, 0, count, 1, 2))  # メールボックスエラー
        if body[1] >> 4 != 2:
            answer = struct.pack("<HBBHI", 8 << 12, 7, 0, 0, 0x06010000)  # SDO Information は未対応
        else:
            answer = struct.pack("<H", 3 << 12) + self.sdo(body[2:])
        self.queue.append(struct.pack("<HHBB", len(answer), 0, 0, 3 | count) + answer)

    def sdo(self, req):
        command, index, sub = struct.unpack_from("<BHB", req)
        abort = lambda code: struct.pack("<BHBI", 0x80, index, sub, code)
        if (index, sub) not in self.od:
            known = any(i == index for i, _ in self.od)
            return abort(0x06090011 if known else 0x06020000)
        kind, value, access = self.od[(index, sub)]
        if command & 0x10:
            return abort(0x06010000)  # Complete Access は未対応
        if command >> 5 == 2:
            raw = value if kind == "s" else struct.pack(kind, value)
            if len(raw) <= 4:
                return struct.pack("<BHB", 0x43 | (4 - len(raw)) << 2, index, sub) + raw.ljust(4, b"\0")
            return struct.pack("<BHBI", 0x41, index, sub, len(raw)) + raw
        if command >> 5 != 1 or not command & 2:
            return abort(0x05040001)
        size = 4 - ((command >> 2) & 3) if command & 1 else 4
        if access == "ro":
            return abort(0x06010002)
        if access == "pre" and self.state != PREOP:
            return abort(0x08000022)
        want = struct.calcsize(kind)
        if size != want:
            return abort(0x06070012 if size > want else 0x06070013)
        new = struct.unpack(kind, req[4:4 + want])[0]
        if index in (0x1600, 0x1A00) and sub and new:
            key = (new >> 16, new >> 8 & 0xFF)
            if key[0] and self.MAPPABLE.get(key) != new & 0xFF:
                return abort(0x06040041)
        self.put(index, new, sub)
        if access == "pre":
            self.reload_mapping()
        return struct.pack("<BHBI", 0x60, index, sub, 0)

    def pump_mailbox(self):
        start, length, _, active = self.sm(1)
        if self.queue and active and not self.mbx_full.get(1):
            self.mem[start:start + length] = self.queue.pop(0).ljust(length, b"\0")
            self.set_full(1, True)

    def al_control(self, value):
        super().al_control(value)
        if self.state == INIT:
            self.queue.clear()
            self.set_full(0, False)
            self.set_full(1, False)

    # ---- CiA 402 ----
    STATUS = {"Switch on disabled": 0x0240, "Ready to switch on": 0x0221, "Switched on": 0x0223,
              "Operation enabled": 0x0227, "Quick stop active": 0x0207, "Fault": 0x0208}

    def on_outputs_lost(self):
        self.trip(0x8181)

    def trip(self, code):
        """異常で止める。コードの意味はメーカーごとに違う。ここの値は、この教材だけのもの。"""
        self.power, self.error = "Fault", code

    def application(self):
        if self.state == OP:
            data, at = self.outputs(), 0
            for index, sub, bits in self.rx_pdo:
                if index:
                    self.put(index, struct.unpack_from(self.od[(index, sub)][0], data, at)[0], sub)
                at += bits // 8
        elif self.power == "Operation enabled":
            self.power = "Switch on disabled"
        control = self.get(0x6040)
        rising_reset = control & 0x80 and not self.last_control & 0x80
        self.last_control = control
        if self.power == "Fault":
            if rising_reset:
                self.power, self.error = "Switch on disabled", 0
        elif not control & 0x02:
            self.power = "Switch on disabled"
        elif control & 0x07 == 0x06:
            self.power = "Ready to switch on"
        elif control & 0x0F == 0x07 and self.power in ("Ready to switch on", "Operation enabled"):
            self.power = "Switched on"
        elif control & 0x0F == 0x0F and self.power == "Switched on":
            self.power = "Operation enabled"
        elif not control & 0x04 and self.power == "Operation enabled":
            self.power = "Switch on disabled"
        self.put(0x6061, self.get(0x6060) if self.get(0x6060) == 8 else 0)
        if self.power == "Operation enabled" and self.get(0x6061) == 8:
            if abs(self.get(0x607A) - self.get(0x6064)) > self.get(0x6065):
                self.trip(0x8611)  # 目標が現在位置から離れすぎた
            else:
                self.put(0x6064, self.get(0x607A))
        self.put(0x603F, self.error)
        self.put(0x6041, self.STATUS[self.power])
        self.set_inputs(b"".join(
            struct.pack(self.od[(i, s)][0], self.get(i, s)) if i else bytes(bits // 8) for i, s, bits in self.tx_pdo))


KINDS = {"coupler": Slave, "di": DigitalIn, "do": DigitalOut, "drive": Drive}


class Bus:
    """スレーブを一列につないだもの。transport として Master に渡せる。"""

    def __init__(self, kinds="coupler,di,do,drive", clock=None, verbose=False, seed=1):
        self.time, self.clock, self.verbose = 0.0, clock, verbose
        self.random = random.Random(seed)
        self.cut = None          # この番号のスレーブの「後ろ」でケーブルが切れている (0 から数える)
        self.loss = 0.0          # フレームが消える割合
        self.noise = None        # (スレーブ番号, 割合): このスレーブの入口で壊れる
        self.slaves = []
        for kind in kinds.split(","):
            self.slaves.append(KINDS[kind](self))
        self.update_links()

    def log(self, text):
        if self.verbose:
            print(f"[{self.now():9.4f}] {text}", flush=True)

    def now(self):
        return self.clock() if self.clock else self.time

    def sleep(self, seconds):
        """仮想の時間を進める。スレーブのウォッチドッグなども動く。"""
        end = self.time + seconds
        while self.time < end - 1e-12:
            self.time = min(end, self.time + 0.001)
            self.poll()

    def poll(self):
        for s in self.slaves:
            s.poll()

    def alive(self):
        return len(self.slaves) if self.cut is None else self.cut + 1

    def update_links(self):
        for i, s in enumerate(self.slaves):
            linked = [i < self.alive(), i + 1 < self.alive(), False, False]
            value = 0x0001
            for port, up in enumerate(linked):
                value |= (1 << 4 + port | 1 << 9 + 2 * port) if up else 1 << 8 + 2 * port
            struct.pack_into("<H", s.mem, 0x0110, value)

    def unplug(self, after):
        self.cut = after
        self.slaves[after].mem[0x0311] = min(255, self.slaves[after].mem[0x0311] + 1)
        self.update_links()

    def replug(self, power_cycled=False):
        if power_cycled and self.cut is not None:
            for s in self.slaves[self.cut + 1:]:
                s.power_on()
        self.cut = None
        self.update_links()

    def __call__(self, frame):
        self.poll()
        datagrams = unpack_frame(frame)
        if datagrams is None or self.random.random() < self.loss:
            return None
        for i, slave in enumerate(self.slaves[:self.alive()]):
            if self.noise and i == self.noise[0] and self.random.random() < self.noise[1]:
                m = slave.mem
                m[0x0300], m[0x0301] = min(255, m[0x0300] + 1), min(255, m[0x0301] + 1)
                m[0x030C] = min(255, m[0x030C] + 1)
                for later in self.slaves[i + 1:self.alive()]:
                    for reg in (0x0308, 0x030C):
                        later.mem[reg] = min(255, later.mem[reg] + 1)
                return None  # FCS が合わないので、マスターの NIC が捨てる
            for d in datagrams:
                self.execute(slave, d)
        self.poll()
        src = bytes([frame[6] | 0x02]) + frame[7:12]  # 本物の ESC も、送信元 MAC のこのビットを立てる
        return pack_frame(datagrams, frame[:6], src)

    def execute(self, slave, d):
        name = d.name
        if name in ("LRD", "LWR", "LRW"):
            return self.logical(slave, d)
        if name == "NOP" or d.cmd > 14:
            return
        if name[0] == "A":
            hit = d.adp == 0
            d.adp = (d.adp + 1) & 0xFFFF
        elif name[0] == "F":
            station, alias = struct.unpack_from("<HH", slave.mem, 0x0010)
            use_alias = struct.unpack_from("<I", slave.mem, 0x0100)[0] & 1 << 24
            hit = d.adp == station or bool(use_alias and d.adp == alias)
        else:
            hit = True
            d.adp = (d.adp + 1) & 0xFFFF
        size, sent = len(d.data), bytes(d.data)
        if name in ("ARMW", "FRMW"):  # 1 台が読み、残り全部が書く
            if hit:
                data = slave.read(d.ado, size)
                if data is not None:
                    d.data[:] = data
                    d.wkc += 1
            elif slave.write(d.ado, sent):
                d.wkc += 1
            return
        if not hit:
            return
        if name[1:] in ("PRD", "RD", "PRW", "RW"):
            data = slave.read(d.ado, size)
            if data is not None:
                d.data[:] = bytes(a | b for a, b in zip(sent, data)) if name[0] == "B" else data
                d.wkc += 1
        if name[1:] in ("PWR", "WR", "PRW", "RW"):
            if slave.write(d.ado, sent):
                d.wkc += 2 if name.endswith("RW") else 1

    def logical(self, slave, d):
        """FMMU で、論理アドレスをスレーブのメモリーへ写す。"""
        sent = bytes(d.data)
        did_read = did_write = False
        for n in range(8):
            log, length, bit0, bit7, phys, pbit, kind, active = struct.unpack_from("<IHBBHBBB", slave.mem, 0x0600 + 16 * n)
            if not active & 1 or not length:
                continue
            bits = [(log - d.logical) * 8 + bit0 + k for k in range((length - 1) * 8 + bit7 - bit0 + 1)]
            pairs = [(b, k + pbit) for k, b in enumerate(bits) if 0 <= b < len(sent) * 8]
            if not pairs:
                continue
            first, last = pairs[0][1] // 8, pairs[-1][1] // 8
            if kind & 1 and d.name in ("LRD", "LRW"):
                data = slave.read(phys + first, last - first + 1)
                if data is not None:
                    for b, p in pairs:
                        bit = data[p // 8 - first] >> p % 8 & 1
                        d.data[b // 8] = d.data[b // 8] & ~(1 << b % 8) | bit << b % 8
                    did_read = True
            if kind & 2 and d.name in ("LWR", "LRW"):
                data = bytearray(slave.mem[phys + first:phys + last + 1])
                for b, p in pairs:
                    bit = sent[b // 8] >> b % 8 & 1
                    data[p // 8 - first] = data[p // 8 - first] & ~(1 << p % 8) | bit << p % 8
                did_write |= slave.write(phys + first, bytes(data))
        d.wkc += did_read + did_write * (2 if d.name == "LRW" else 1)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--iface", required=True, help="つなぐ NIC (例: veth1)。実機の NIC は指定しない")
    ap.add_argument("--slaves", default="coupler,di,do,drive", help="coupler, di, do, drive を , でつなぐ")
    ap.add_argument("--loss", type=float, default=0, help="フレームが消える割合 (0〜1)")
    ap.add_argument("--noise", metavar="N:割合", help="N 番目 (0 から) の入口でフレームが壊れる")
    ap.add_argument("--unplug", metavar="N@秒", help="起動から指定の秒数で、N 番目の後ろのケーブルを抜く")
    ap.add_argument("--replug", type=float, metavar="秒", help="指定の秒数で、ケーブルを戻す")
    ap.add_argument("--pcap", metavar="ファイル", help="送受信を pcap 形式で記録する")
    ap.add_argument("--dc-required", action="store_true", help="ドライブが SYNC0 なしの SAFEOP を拒否する")
    args = ap.parse_args()

    import socket
    t0 = time.monotonic()
    bus = Bus(args.slaves, clock=lambda: time.monotonic() - t0, verbose=True)
    bus.loss = args.loss
    if args.noise:
        n, rate = args.noise.split(":")
        bus.noise = (int(n), float(rate))
    if args.dc_required:
        for s in bus.slaves:
            if isinstance(s, Drive):
                s.faults.add("dc_required")
    unplug = args.unplug and (int(args.unplug.split("@")[0]), float(args.unplug.split("@")[1]))
    replug = args.replug
    capture = open(args.pcap, "wb", buffering=0) if args.pcap else None
    if capture:
        capture.write(struct.pack("<IHHiIII", 0xA1B2C3D4, 2, 4, 0, 0, 65535, 1))

    def record(data):
        if capture:
            t = time.time()
            capture.write(struct.pack("<IIII", int(t), int(t % 1 * 1e6), len(data), len(data)) + data)

    s = socket.socket(socket.AF_PACKET, socket.SOCK_RAW, socket.htons(0x88A4))
    s.bind((args.iface, 0))
    s.settimeout(0.002)
    bus.log(f"{args.iface} で {len(bus.slaves)} 台を開始")
    while True:
        if unplug and bus.now() >= unplug[1]:
            bus.unplug(unplug[0])
            bus.log(f"{unplug[0]} 番の後ろのケーブルを抜いた")
            unplug = None
        if replug and bus.now() >= replug:
            bus.replug()
            bus.log("ケーブルを戻した")
            replug = None
        try:
            frame, addr = s.recvfrom(2048)
        except socket.timeout:
            bus.poll()
            continue
        if addr[2] == socket.PACKET_OUTGOING:
            continue
        reply = bus(frame)
        if reply:
            s.send(reply)
        record(frame)
        if reply:
            record(reply)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit(0)
