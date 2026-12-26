# AL Status Code

スレーブが、状態を変えられなかった(または自分から下げた)**理由の番号**です。レジスター `0x0134` にあります。

## 読み方

- AL Status (`0x0130`) の**ビット 4 が 1 のとき**だけ意味があります。
- 番号は「装置が何に困ったか」です。「誰が悪いか」ではありません。`0x001B` は「出力が来ない」と言っているだけで、理由は PC の側にあることが多いです。
- `0x8000` 以上は、メーカー独自です。

```bash
ethercat reg_read -p 0 -t uint16 0x0134
```

## よく出る 5 つ

| 番号 | 一言で言うと |
|---|---|
| `0x0011` | 順番を飛ばした。または、ACK していない |
| `0x001B` | 出力が 100 ms 届かなかった |
| `0x001D` / `0x001E` | PDO の合計と、SM の長さが違う |
| `0x0030` | DC の設定が、装置の期待と違う |
| `0x002C` / `0x001A` | 時刻が合っていない |

## 一覧

「IgH の文章」は、`dmesg` に出る英語です。SOEM は、少し違う言い方をします。

| 番号 | IgH の文章 | 意味 | まず見るもの |
|---|---|---|---|
| `0x0001` | Unspecified error | 分類できないエラー | 装置の説明書、`0x603F`、`0x10F3` |
| `0x0002` | No Memory | 装置のメモリー不足 | 設定した PDO やメールボックスの大きさ |
| `0x0011` | Invalid requested state change | 許されない状態の変更 | 1 段ずつ要求しているか。先に ACK したか |
| `0x0012` | Unknown requested state | 知らない状態を要求された | `0x0120` に書いた値 |
| `0x0013` | Bootstrap not supported | BOOT に対応していない | 更新の手順 |
| `0x0014` | No valid firmware | 正しいファームウェアがない | メーカーの手順で書き直す |
| `0x0015` | Invalid mailbox configuration | メールボックスの設定が違う (BOOT) | BOOT 用の SM0、SM1 |
| `0x0016` | Invalid mailbox configuration | メールボックスの設定が違う (PREOP) | SII の値と SM0、SM1 |
| `0x0017` | Invalid sync manager configuration | SM の設定が違う | `0x0800` からの、場所、長さ、制御 |
| `0x0018` | No valid inputs available | 正しい入力がない | 装置側の準備。センサーや電源 |
| `0x0019` | No valid outputs | 正しい出力がない | 周期通信を先に始めたか |
| `0x001A` | Synchronization error | 同期エラー | [周期と時刻](../debug/timing.md) |
| `0x001B` | Sync manager watchdog | ウォッチドッグの時間切れ | [運転中に落ちる](../debug/op-drop.md#0x001b-のとき) |
| `0x001C` | Invalid sync manager types | SM の種類が違う | `0x1C00` と SM の制御 |
| `0x001D` | Invalid output configuration | 出力の設定が違う | `0x1C12`、`0x1600` と SM2 の長さ |
| `0x001E` | Invalid input configuration | 入力の設定が違う | `0x1C13`、`0x1A00` と SM3 の長さ |
| `0x001F` | Invalid watchdog configuration | ウォッチドッグの設定が違う | `0x0400`、`0x0420`、SM2 の制御 |
| `0x0020` | Slave needs cold start | 電源の入れ直しが必要 | 設定を変えた後か |
| `0x0021` | Slave needs INIT | INIT に戻す必要がある | INIT からやり直す |
| `0x0022` | Slave needs PREOP | PREOP に戻す必要がある | PREOP からやり直す |
| `0x0023` | Slave needs SAFEOP | SAFEOP に戻す必要がある | SAFEOP からやり直す |
| `0x0024` | Invalid Input Mapping | 入力のマッピングが違う | `0x1A00` の項目 |
| `0x0025` | Invalid Output Mapping | 出力のマッピングが違う | `0x1600` の項目 |
| `0x0026` | Inconsistent Settings | 設定どうしが矛盾している | 周期、モード、PDO の組み合わせ |
| `0x0027` | Freerun not supported | Free Run に対応していない | [同期モード](../dc/sync-modes.md)。DC が必要か |
| `0x0028` | Synchronization not supported | その同期の方法に対応していない | `0x1C32:04` |
| `0x0029` | Freerun needs 3 Buffer Mode | Free Run には 3 バッファーが必要 | SM の制御 |
| `0x002A` | Background Watchdog | 装置の内部の監視の時間切れ | 装置の負荷 |
| `0x002B` | No Valid Inputs and Outputs | 正しい入力も出力もない | 周期通信、FMMU |
| `0x002C` | Fatal Sync Error | 重大な同期エラー | SYNC0 と周期。続けて間に合っていない |
| `0x002D` | No Sync Error | **同期の合図が来ない**(「エラーなし」ではない) | `0x0981`、開始時刻 `0x0990` |
| `0x0030` | Invalid DC SYNCH configuration | DC の設定が違う | `AssignActivate`、SYNC0 の周期 |
| `0x0031` | Invalid DC latch configuration | DC のラッチの設定が違う | ラッチを使う設定か |
| `0x0032` | PLL error | 装置の PLL が合わない | 周期の揺れ、時計の合わせ方 |
| `0x0033` | DC Sync IO Error | DC の入出力のエラー | 装置の説明書 |
| `0x0034` | DC Sync Timeout Error | DC の合図の時間切れ | 合図が途切れていないか |
| `0x0035` | DC Invalid Sync Cycle Time | 同期の周期が受け入れられない | 装置が許す周期、`0x60C2` |
| `0x0036` | DC Sync0 Cycle Time | SYNC0 の周期が合わない | `0x09A0` と装置の仕様 |
| `0x0037` | DC Sync1 Cycle Time | SYNC1 の周期が合わない | `0x09A4` と装置の仕様 |
| `0x0041` | MBX_AOE | AoE のエラー | — |
| `0x0042` | MBX_EOE | EoE のエラー | EoE を使わない設定で比べる |
| `0x0043` | MBX_COE | CoE のエラー | SDO の履歴 |
| `0x0044` | MBX_FOE | FoE のエラー | ファイル名、パスワード |
| `0x0045` | MBX_SOE | SoE のエラー | — |
| `0x004F` | MBX_VOE | VoE のエラー | — |
| `0x0050` | EEPROM No Access | EEPROM に触れない | `0x0500` の番 |
| `0x0051` | EEPROM Error | EEPROM のエラー | 内容の破損、部品の故障 |
| `0x0060` | Slave Restarted Locally | 装置が自分で再起動した | 電源の電圧、装置の故障 |

出典: IgH の [`master/fsm_change.c`](https://gitlab.com/etherlab.org/ethercat/-/blob/4e69dfea1e11abd4664220c822cf4718776ccd7f/master/fsm_change.c#L383-432) の表。日本語の意味と「まず見るもの」は、このドキュメントで付けた説明です。装置によって、使い方が違うことがあります。
