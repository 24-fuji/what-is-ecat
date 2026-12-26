"""EtherCAT フレームの組み立てと分解。標準ライブラリーだけで動く。

実機にも仮想スレーブ (ecat_sim.py) にも、同じ Master クラスで送れる。
"""
import struct

ETHERTYPE = 0x88A4
CMD = ["NOP", "APRD", "APWR", "APRW", "FPRD", "FPWR", "FPRW", "BRD", "BWR", "BRW",
       "LRD", "LWR", "LRW", "ARMW", "FRMW"]
CMD_NO = {name: i for i, name in enumerate(CMD)}
STATE = {1: "INIT", 2: "PREOP", 3: "BOOT", 4: "SAFEOP", 8: "OP"}
STATE_NO = {name: i for i, name in STATE.items()}

# (先頭アドレス, 長さ, 名前)。全部ではなく、デバッグでよく見るものだけ
REGISTERS = [
    (0x0000, 1, "Type"), (0x0004, 1, "FMMU count"), (0x0005, 1, "SM count"), (0x0008, 2, "ESC Features"),
    (0x0010, 2, "Station Address"), (0x0012, 2, "Station Alias"),
    (0x0100, 4, "DL Control"), (0x0110, 2, "DL Status"),
    (0x0120, 2, "AL Control"), (0x0130, 2, "AL Status"), (0x0134, 2, "AL Status Code"),
    (0x0300, 8, "RX Error Counter"), (0x0308, 4, "Forwarded RX Error"),
    (0x030C, 1, "Processing Unit Error"), (0x030D, 1, "PDI Error"), (0x0310, 4, "Lost Link Counter"),
    (0x0400, 2, "Watchdog Divider"), (0x0410, 2, "Watchdog PDI"), (0x0420, 2, "Watchdog Process Data"),
    (0x0440, 2, "Watchdog Status"), (0x0442, 1, "Watchdog Counter PD"),
    (0x0500, 2, "SII Config"), (0x0502, 2, "SII Control"), (0x0504, 4, "SII Address"), (0x0508, 8, "SII Data"),
    (0x0600, 0x100, "FMMU"), (0x0800, 0x80, "SM"),
    (0x0900, 0x10, "DC Receive Time"), (0x0910, 8, "DC System Time"), (0x0920, 8, "DC Time Offset"),
    (0x0928, 4, "DC Delay"), (0x092C, 4, "DC Time Difference"), (0x0980, 2, "DC Activation"),
    (0x0990, 8, "DC Start Time"), (0x09A0, 4, "DC SYNC0 Cycle"), (0x09A4, 4, "DC SYNC1 Cycle"),
]

AL_CODE = {
    0x0000: "No error", 0x0001: "Unspecified error", 0x0011: "Invalid requested state change",
    0x0012: "Unknown requested state", 0x0013: "Bootstrap not supported",
    0x0016: "Invalid mailbox configuration", 0x0017: "Invalid sync manager configuration",
    0x0018: "No valid inputs available", 0x0019: "No valid outputs", 0x001A: "Synchronization error",
    0x001B: "Sync manager watchdog", 0x001D: "Invalid output configuration",
    0x001E: "Invalid input configuration", 0x002C: "Fatal Sync Error",
    0x0030: "Invalid DC SYNCH configuration",
}


def state_name(value):
    return STATE.get(value & 0x0F, f"0x{value & 0x0F:X}?") + ("+ERR" if value & 0x10 else "")


def reg_name(address):
    if 0x0600 <= address < 0x0700:
        return f"FMMU{(address - 0x600) // 16}+0x{address % 16:X}"
    if 0x0800 <= address < 0x0880:
        return f"SM{(address - 0x800) // 8}+0x{address % 8:X}"
    for start, size, name in REGISTERS:
        if start <= address < start + size:
            return name + (f"+{address - start}" if address != start else "")
    return "RAM" if address >= 0x1000 else ""


class Datagram:
    """1 つの命令。adp/ado は位置・局アドレスとレジスター番地、LRx では logical を使う。"""

    def __init__(self, cmd, adp=0, ado=0, data=b"", logical=None, wkc=0, index=0, irq=0):
        self.cmd = CMD_NO[cmd] if isinstance(cmd, str) else cmd
        if logical is not None:
            adp, ado = logical & 0xFFFF, logical >> 16
        self.adp, self.ado = adp & 0xFFFF, ado & 0xFFFF
        self.data, self.wkc, self.index, self.irq = bytearray(data), wkc, index, irq
        self.circulating = False

    @property
    def name(self):
        return CMD[self.cmd] if self.cmd < len(CMD) else f"CMD{self.cmd}"

    @property
    def logical(self):
        return self.adp | self.ado << 16

    def pack(self, more):
        length = len(self.data) | (0x4000 if self.circulating else 0) | (0x8000 if more else 0)
        return (struct.pack("<BBHHHH", self.cmd, self.index, self.adp, self.ado, length, self.irq)
                + bytes(self.data) + struct.pack("<H", self.wkc))

    def __str__(self):
        if self.name in ("LRD", "LWR", "LRW"):
            where = f"log=0x{self.logical:08X}"
        else:
            where = f"adp=0x{self.adp:04X} ado=0x{self.ado:04X}"
            where += f" ({reg_name(self.ado)})" if reg_name(self.ado) else ""
        text = self.data[:16].hex(" ") + (" ..." if len(self.data) > 16 else "")
        return f"{self.name:4} {where} len={len(self.data)} wkc={self.wkc} | {text}"


def pack_frame(datagrams, dst=b"\xff" * 6, src=b"\x02\0\0\0\0\x01"):
    body = b"".join(d.pack(i < len(datagrams) - 1) for i, d in enumerate(datagrams))
    frame = dst + src + struct.pack(">H", ETHERTYPE) + struct.pack("<H", len(body) | 0x1000) + body
    return frame.ljust(60, b"\0")  # Ethernet の最小長。FCS の 4 バイトは NIC が付ける


def unpack_frame(frame):
    """Datagram のリストを返す。EtherCAT でなければ None。壊れていれば ValueError。"""
    offset = 14
    ethertype = struct.unpack(">H", frame[12:14])[0]
    if ethertype == 0x8100:  # VLAN タグ
        ethertype, offset = struct.unpack(">H", frame[16:18])[0], 18
    if ethertype != ETHERTYPE:
        return None
    head = struct.unpack_from("<H", frame, offset)[0]
    if head >> 12 != 1:
        return None
    pos, end = offset + 2, offset + 2 + (head & 0x07FF)
    if end > len(frame):
        raise ValueError("EtherCAT ヘッダーの長さが、フレームより長い")
    out, more = [], True
    while more:
        if pos + 12 > end:
            raise ValueError("データグラムが途中で切れている")
        cmd, index, adp, ado, length, irq = struct.unpack_from("<BBHHHH", frame, pos)
        size = length & 0x07FF
        if pos + 12 + size > end:
            raise ValueError("データグラムが途中で切れている")
        d = Datagram(cmd, adp, ado, frame[pos + 10:pos + 10 + size],
                     wkc=struct.unpack_from("<H", frame, pos + 10 + size)[0], index=index, irq=irq)
        d.circulating = bool(length & 0x4000)
        out.append(d)
        more, pos = bool(length & 0x8000), pos + 12 + size
    return out


class Timeout(Exception):
    """フレームが戻らなかった。WKC=0 とは意味が違うので、別の例外にしている。"""


class SdoAbort(Exception):
    def __init__(self, code):
        super().__init__(f"SDO abort 0x{code:08X}")
        self.code = code


class Master:
    """勉強用の小さなマスター。transport(frame) は、戻ってきたフレームか None を返す関数。"""

    def __init__(self, transport, trace=False):
        self.transport, self.trace, self.index, self.mbx_count = transport, trace, 0, 0

    def send(self, *datagrams):
        for d in datagrams:
            self.index = (self.index + 1) & 0xFF
            d.index = self.index
        reply = self.transport(pack_frame(list(datagrams)))
        if reply is None:
            raise Timeout("フレームが戻らない")
        result = unpack_frame(reply)
        if self.trace:
            for d in result:
                print("   ", d)
        return result

    def read(self, cmd, adp, ado, size):
        d = self.send(Datagram(cmd, adp, ado, bytes(size)))[0]
        return bytes(d.data), d.wkc

    def write(self, cmd, adp, ado, data):
        return self.send(Datagram(cmd, adp, ado, data))[0].wkc

    # --- よく使う手順 ---
    def scan(self):
        """台数を数え、1001 から順に局アドレスを付ける。"""
        count = self.read("BRD", 0, 0x0000, 1)[1]
        for i in range(count):
            self.write("APWR", -i, 0x0010, struct.pack("<H", 1001 + i))
        return count

    def al_status(self, station):
        data, wkc = self.read("FPRD", station, 0x0130, 6)
        if wkc != 1:
            return None, None
        return struct.unpack_from("<H", data, 0)[0], struct.unpack_from("<H", data, 4)[0]

    def request(self, station, state, ack=False, tries=20):
        """状態を要求し、(AL Status, AL Status Code) を返す。"""
        value = STATE_NO[state] | (0x10 if ack else 0)
        self.write("FPWR", station, 0x0120, struct.pack("<H", value))
        for _ in range(tries):
            status, code = self.al_status(station)
            if status is not None and (status & 0x10 or status == STATE_NO[state]):
                break
        return status, code

    def sii_read(self, station, word):
        self.write("FPWR", station, 0x0502, struct.pack("<HI", 0x0100, word))
        for _ in range(100):
            data, _ = self.read("FPRD", station, 0x0502, 10)
            if not data[1] & 0x80:
                return struct.unpack_from("<I", data, 6)[0]
        raise Timeout("SII の読み出しが終わらない")

    def set_sm(self, station, number, start, length, control, enable=1):
        return self.write("FPWR", station, 0x0800 + 8 * number,
                          struct.pack("<HHBBBB", start, length, control, 0, enable, 0))

    def set_fmmu(self, station, number, logical, length, physical, direction):
        """direction: 1 = マスターが読む (入力)、2 = マスターが書く (出力)"""
        return self.write("FPWR", station, 0x0600 + 16 * number,
                          struct.pack("<IHBBHBBB3x", logical, length, 0, 7, physical, 0, direction, 1))

    def mailbox(self, station, kind, payload, rx=(0x1000, 128), tx=(0x1080, 128), tries=100):
        """SM0 に書き、SM1 が満杯になるのを待って読む。"""
        self.mbx_count = self.mbx_count % 7 + 1
        packet = struct.pack("<HHBB", len(payload), 0, 0, kind | self.mbx_count << 4) + payload
        if self.write("FPWR", station, rx[0], packet.ljust(rx[1], b"\0")) != 1:
            raise RuntimeError("メールボックスに書けない (WKC=0)。状態と SM0 の設定を確かめる")
        for _ in range(tries):
            status, _ = self.read("FPRD", station, 0x080D, 1)
            if status[0] & 0x08:
                data, _ = self.read("FPRD", station, tx[0], tx[1])
                size, _, _, kind = struct.unpack_from("<HHBB", data)
                return kind & 0x0F, data[6:6 + size]
        raise Timeout("メールボックスの返事がない")

    def sdo_upload(self, station, index, sub):
        _, r = self.mailbox(station, 3, struct.pack("<HBHB4x", 2 << 12, 0x40, index, sub))
        if r[2] == 0x80:
            raise SdoAbort(struct.unpack_from("<I", r, 6)[0])
        if r[2] & 0x02:  # expedited: 4 バイト以下を 1 回で送る形
            return r[6:10 - ((r[2] >> 2) & 3)]
        return r[10:10 + struct.unpack_from("<I", r, 6)[0]]

    def sdo_download(self, station, index, sub, data):
        head = 0x23 | (4 - len(data)) << 2
        _, r = self.mailbox(station, 3, struct.pack("<HBHB", 2 << 12, head, index, sub) + data.ljust(4, b"\0"))
        if r[2] == 0x80:
            raise SdoAbort(struct.unpack_from("<I", r, 6)[0])


def raw_socket(ifname, timeout=0.02):
    """実際の NIC で送る transport。Linux 専用で、CAP_NET_RAW (root) が必要。"""
    import socket
    import time
    s = socket.socket(socket.AF_PACKET, socket.SOCK_RAW, socket.htons(ETHERTYPE))
    s.bind((ifname, 0))

    def transport(frame):
        s.send(frame)
        end = time.monotonic() + timeout
        while (left := end - time.monotonic()) > 0:
            s.settimeout(left)
            try:
                reply, addr = s.recvfrom(2048)
            except socket.timeout:
                break
            # 自分が送った分を捨て、番号 (index) が同じものだけを受け取る
            if addr[2] != socket.PACKET_OUTGOING and len(reply) > 17 and reply[17] == frame[17]:
                return reply
        return None

    return transport
