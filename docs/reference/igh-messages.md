# IgH のログ一覧

`dmesg` に出る、IgH EtherCAT Master のおもな文章と、その意味です。`…` は、数字や名前が入る所です。

## 行の始まり

| 始まり | どこの話か |
|---|---|
| `EtherCAT 0: …` | マスター 0 |
| `EtherCAT 0-3: …` | マスター 0 の、位置 3 のスレーブ |
| `EtherCAT ERROR` / `WARNING` | 重さ |

## 読むときのこつ

1. **時刻の順に並べ、最初の `ERROR` か `WARNING` を探します**。後の行は、その結果であることが多いです。
2. フレームとドメインの集計は、約 1 秒に 1 回だけまとめて出ます。**本当に起きた時刻は、表示より最大 1 秒ほど前**です。
3. 起動中の WKC の変化は正常です。全台が OP になった後の行だけを見ます。

## つながりとリンク

| 文章 | 意味と次の一手 | ソース |
|---|---|---|
| `Link state of … changed to UP / DOWN.` | PC の NIC のリンクが変わった。DOWN なら最初のケーブルか、最初の機器の電源 | [`device.c`](https://gitlab.com/etherlab.org/ethercat/-/blob/4e69dfea1e11abd4664220c822cf4718776ccd7f/master/device.c#L717) |
| `… slave(s) responding on main device. Re-scanning…` | 台数が変わったので、調べ直す。運転中に出たら、断線か電源 | [`fsm_master.c`](https://gitlab.com/etherlab.org/ethercat/-/blob/4e69dfea1e11abd4664220c822cf4718776ccd7f/master/fsm_master.c#L297) |
| `Slave states on main device: ….` | 全台の状態をまとめたもの。`PREOP, OP` のように並んだら、そろっていない | [`fsm_master.c`](https://gitlab.com/etherlab.org/ethercat/-/blob/4e69dfea1e11abd4664220c822cf4718776ccd7f/master/fsm_master.c#L334) |
| `Bus scanning completed in … ms.` | 調べ終わった。繰り返し出るなら、つながりが不安定 | [`fsm_master.c`](https://gitlab.com/etherlab.org/ethercat/-/blob/4e69dfea1e11abd4664220c822cf4718776ccd7f/master/fsm_master.c#L983) |

## フレーム

| 文章 | 意味と次の一手 | ソース |
|---|---|---|
| `… datagram(s) TIMED OUT!` | 時間内に戻らなかった。線の上の損失か、PC の遅れ | [`master.c`](https://gitlab.com/etherlab.org/ethercat/-/blob/4e69dfea1e11abd4664220c822cf4718776ccd7f/master/master.c#L1281) |
| `… datagram(s) UNMATCHED!` | 待っていないものが戻った。**遅れて届いた**ことが多い | [`master.c`](https://gitlab.com/etherlab.org/ethercat/-/blob/4e69dfea1e11abd4664220c822cf4718776ccd7f/master/master.c#L1293) |
| `… frame(s) CORRUPTED!` | 中身の形がおかしい。別の機器が混ざっていないか | [`master.c`](https://gitlab.com/etherlab.org/ethercat/-/blob/4e69dfea1e11abd4664220c822cf4718776ccd7f/master/master.c#L1287) |

## プロセスデータ

| 文章 | 意味と次の一手 | ソース |
|---|---|---|
| `Domain …: Working counter changed to a/b.` | 実際 / 期待。起動中は正常。運転中なら [WKC](../debug/wkc.md) | [`domain.c`](https://gitlab.com/etherlab.org/ethercat/-/blob/4e69dfea1e11abd4664220c822cf4718776ccd7f/master/domain.c#L615) |

## 状態

| 文章 | 意味と次の一手 | ソース |
|---|---|---|
| `Failed to set … state, slave refused state change (…).` | 断られた。すぐ下の `AL status message` を読む | [`fsm_change.c`](https://gitlab.com/etherlab.org/ethercat/-/blob/4e69dfea1e11abd4664220c822cf4718776ccd7f/master/fsm_change.c#L330) |
| `AL status message 0x…: "…".` | [AL Status Code](al-status-codes.md)。**一番大事な行** | [`fsm_change.c`](https://gitlab.com/etherlab.org/ethercat/-/blob/4e69dfea1e11abd4664220c822cf4718776ccd7f/master/fsm_change.c#L471) |
| `Timeout after … ms while setting state ….` | 断られもせず、変わりもしない。装置の準備、周期通信 | [`fsm_change.c`](https://gitlab.com/etherlab.org/ethercat/-/blob/4e69dfea1e11abd4664220c822cf4718776ccd7f/master/fsm_change.c#L346) |
| `Changed to … in the meantime.` | 待っている間に、別の状態になった。その状態から考える | [`fsm_change.c`](https://gitlab.com/etherlab.org/ethercat/-/blob/4e69dfea1e11abd4664220c822cf4718776ccd7f/master/fsm_change.c#L320) |
| `Acknowledged state ….` | エラーを確認した。この前に、理由の行があるはず | [`fsm_change.c`](https://gitlab.com/etherlab.org/ethercat/-/blob/4e69dfea1e11abd4664220c822cf4718776ccd7f/master/fsm_change.c#L571) |

## 設定

| 文章 | 意味と次の一手 | ソース |
|---|---|---|
| `SDO configuration failed.` | 起動のときの SDO が失敗。近くの行の番号とコードを見る | [`fsm_slave_config.c`](https://gitlab.com/etherlab.org/ethercat/-/blob/4e69dfea1e11abd4664220c822cf4718776ccd7f/master/fsm_slave_config.c#L856) |
| `SDO download 0x… (… bytes) aborted.` | 続きの行に [abort コード](sdo-abort-codes.md)がある | [`fsm_coe.c`](https://gitlab.com/etherlab.org/ethercat/-/blob/4e69dfea1e11abd4664220c822cf4718776ccd7f/master/fsm_coe.c#L1654) |
| `Failed to set number of entries.` | マッピングを変えられない。固定の PDO か、項目が不正 | [`fsm_pdo_entry.c`](https://gitlab.com/etherlab.org/ethercat/-/blob/4e69dfea1e11abd4664220c822cf4718776ccd7f/master/fsm_pdo_entry.c#L505) |
| `PDO entry 0x…:.. is not mapped.` | プログラムが、設定した PDO にない項目を使おうとした | [`slave_config.c`](https://gitlab.com/etherlab.org/ethercat/-/blob/4e69dfea1e11abd4664220c822cf4718776ccd7f/master/slave_config.c#L945) |
| `Slave type mismatch. …` | 同じ位置を、別の識別番号で設定した | [`master.c`](https://gitlab.com/etherlab.org/ethercat/-/blob/4e69dfea1e11abd4664220c822cf4718776ccd7f/master/master.c#L2590) |
| `Slave has less FMMUs (…) than requested (…).` | 装置の FMMU が足りない。ドメインの分け方 | [`fsm_slave_config.c`](https://gitlab.com/etherlab.org/ethercat/-/blob/4e69dfea1e11abd4664220c822cf4718776ccd7f/master/fsm_slave_config.c#L1289) |
| `Attached slave does not support CoE!` | SII では、CoE に非対応。位置の間違いか、SII の破損 | [`slave_config.c`](https://gitlab.com/etherlab.org/ethercat/-/blob/4e69dfea1e11abd4664220c822cf4718776ccd7f/master/slave_config.c#L1049) |

## 識別情報 (SII)

| 文章 | 意味と次の一手 | ソース |
|---|---|---|
| `Failed to fetch SII contents.` | EEPROM を読めない。通信の不良か、破損 | [`fsm_slave_scan.c`](https://gitlab.com/etherlab.org/ethercat/-/blob/4e69dfea1e11abd4664220c822cf4718776ccd7f/master/fsm_slave_scan.c#L668) |
| `Invalid mailbox settings in SII. …` | メールボックスの情報がおかしい。SDO が使えなくなる | [`fsm_slave_scan.c`](https://gitlab.com/etherlab.org/ethercat/-/blob/4e69dfea1e11abd4664220c822cf4718776ccd7f/master/fsm_slave_scan.c#L783) |

## 時計

| 文章 | 意味と次の一手 | ソース |
|---|---|---|
| `Using slave … as DC reference clock.` | 正常。基準になったスレーブの位置 | [`master.c`](https://gitlab.com/etherlab.org/ethercat/-/blob/4e69dfea1e11abd4664220c822cf4718776ccd7f/master/master.c#L2101) |
| `No application time received up to now, …` | `ecrt_master_application_time()` を呼んでいない、または遅い | [`fsm_master.c`](https://gitlab.com/etherlab.org/ethercat/-/blob/4e69dfea1e11abd4664220c822cf4718776ccd7f/master/fsm_master.c#L1074) |
| `No application time supplied. …` | 同上。SYNC0 の位相が決まらない | [`fsm_slave_config.c`](https://gitlab.com/etherlab.org/ethercat/-/blob/4e69dfea1e11abd4664220c822cf4718776ccd7f/master/fsm_slave_config.c#L1520) |
| `Slave did not sync after … ms.` | 5 秒待っても、差が 10 µs 以下にならない。毎周期の時計の補正を確認 | [`fsm_slave_config.c`](https://gitlab.com/etherlab.org/ethercat/-/blob/4e69dfea1e11abd4664220c822cf4718776ccd7f/master/fsm_slave_config.c#L1480) |

## メールボックス

| 文章 | 意味と次の一手 | ソース |
|---|---|---|
| `CoE Emergency Request received: …` | 装置からの異常の知らせ。続く数字を、装置の説明書で調べる | [`fsm_coe.c`](https://gitlab.com/etherlab.org/ethercat/-/blob/4e69dfea1e11abd4664220c822cf4718776ccd7f/master/fsm_coe.c#L305) |

## 表にないとき

[ログの文章からソースを探す](../debug/README.md#ログの文章からソースを探す)方法で、条件を自分で読めます。文章は、版によって少しずつ違います。この表は 1.6.14 のソースをもとにしています。
