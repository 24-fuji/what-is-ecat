# 通信を記録して読む

ログでは分からないとき、フレームを記録して、**実際に何が流れたか**を見ます。

## 記録する場所

| 方法 | 見えるもの | 注意 |
|---|---|---|
| PC の NIC で `tcpdump` | 送ったフレームと、戻ったフレーム | SOEM で使える |
| IgH の `generic` ドライバー + `tcpdump` | 同上 | 専用ドライバーでは、普通の NIC として見えない |
| IgH のデバッグ用 NIC | 同上 | `./configure --enable-debug-if` でビルドした場合だけ。普段は切る |
| 専用の機器(タップ)を挟む | 線の上の、正確な時刻 | 遅れが加わらない機器を使う |

普通のスイッチのミラーポートは使えません。EtherCAT のフレームが、正しく戻らなくなります。

```bash
sudo tcpdump -i enp3s0 -w ecat.pcap ether proto 0x88a4
```

1 ms 周期だと、1 秒に送りと戻りで 2000 フレームです。**短い時間だけ**、不具合の瞬間をねらって記録します。`-C 50 -W 10` を付けると、50 MB ずつ 10 個のファイルを使い回します。

記録そのものが、PC に負荷をかけます。周期の揺れを調べているときは、記録で症状が変わらないか注意します。

## Wireshark で読む

`ecat.pcap` を開くと、自動で EtherCAT として表示されます。よく使う表示フィルターです。

| 見たいもの | フィルター |
|---|---|
| AL Control(状態の要求) | `ecat.ado == 0x0120` |
| AL Status を読む命令 | `ecat.ado == 0x0130` |
| 特定の局への命令 | `ecat.adp == 0x1003` |
| プロセスデータ (LRW) | `ecat.cmd == 12` |
| WKC が 0 の、戻りのフレーム | `ecat.cnt == 0 && eth.src[0] & 02` |
| メールボックス | `ecat_mailbox` |

- `ecat.cnt` が、ワーキングカウンターです。
- `eth.src[0] & 02` は、[戻りのフレーム](../protocol/frame.md#行きと帰りの見分け方)だけを選びます。送るフレームの WKC はいつも 0 なので、これがないと、全部が引っ掛かります。
- 1 つのフレームに複数のデータグラムがあると、条件はそのどれかに当たれば表示されます。

フィルターの名前は、Wireshark の解析部のソース([packet-ethercat-datagram.c](https://github.com/wireshark/wireshark/blob/master/plugins/epan/ethercat/packet-ethercat-datagram.c))で確かめました。`ecat_mailbox` と、バイトの演算を使う式は、画面では試していません。

## 文字で読む

このリポジトリの [`ecat_decode.py`](../../examples/python/ecat_decode.py) は、記録を 1 行ずつの文字にします。`grep` で探したいときに便利です。

```bash
python3 ecat_decode.py ecat.pcap --limit 20
python3 ecat_decode.py ecat.pcap --errors
```

`--errors` は、戻ってきたのに WKC が 0 のものと、AL Status にエラーが立っているものだけを出します。DC が必要な仮想のドライブを、DC なしで起動したときの記録です。

```text
#9898   3115.131 ms  戻り
    FPRD adp=0x1004 ado=0x0130 (AL Status) len=6 wkc=1 | 12 00 00 00 30 00  <- 状態: PREOP+ERR、AL Status Code 0x0030 Invalid DC SYNCH configuration
```

約 1 万フレームの中から、原因の 1 行が出てきました。

> `--returned` と `--errors` は、送信元 MAC で戻りを見分けます。PC の MAC の先頭バイトに、最初から `0x02` が立っている場合は、正しく分けられません。

## 仮想の通信を記録する

実機がなくても、仮想スレーブとの通信を記録できます。

```bash
cd examples/python
PCAP=/tmp/ecat.pcap ./run_virtual.sh /path/to/slaveinfo veth0
python3 ecat_decode.py /tmp/ecat.pcap --limit 40
```

## 何を探すか

| 知りたいこと | 探すもの |
|---|---|
| 本当に周期どおり送っているか | LRW の、送信の間隔 |
| どの設定の後で、拒否されたか | `0x0120` への書き込みと、次の `0x0130` の間 |
| SDO の中身 | メールボックス(SM0 のアドレス、よくあるのは `0x1000`)への FPWR と、その返事 |
| DC の設定 | `0x0980`〜`0x09A0` への書き込み |
| WKC がいつ変わったか | LRW の `wkc` が変わる、最初のフレーム |

正常なときの記録を 1 つ残しておくと、並べて比べられます。設定の違いは、多くの場合、最初の数百フレームに現れます。

## 注意点

- 壊れたフレーム(FCS が合わない)は、NIC が捨てるので写りません。「送信はあるのに、戻りがない」という形で見えます。
- 記録の時刻は、PC がフレームを処理した時刻です。数 µs〜数十 µs の誤差があります。
