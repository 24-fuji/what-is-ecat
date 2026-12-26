# SDO abort コード

SDO の依頼が**断られた理由**です。返事は届いているので、通信そのものは正常です。返事がない場合は、[SDO の動作](../data/sdo.md#動作)を見てください。

## 番号の読み方

| 始まり | 種類 |
|---|---|
| `0x05…` | やり取りの手順 |
| `0x0601…`、`0x0602…` | 番号、読み書きの向き |
| `0x0604…` | PDO、パラメーターの組み合わせ |
| `0x0607…`、`0x0609…` | 型、長さ、値 |
| `0x08…` | 装置の都合、今の状態 |

## 一覧

| コード | 英語の文章 | 意味 | まず見るもの |
|---|---|---|---|
| `0x05030000` | Toggle bit not changed | 通し番号のビットが変わらない | 通信の抜け。再実行 |
| `0x05040000` | SDO protocol timeout | SDO の時間切れ | 装置の負荷、待ち時間 |
| `0x05040001` | Client/Server command specifier not valid or unknown | 知らない命令 | Complete Access に対応しているか |
| `0x05040005` | Out of memory | 装置のメモリー不足 | 一度に送る大きさ |
| `0x06010000` | Unsupported access to an object | できない読み書き | Complete Access を使っていないか |
| `0x06010001` | Attempt to read a write-only object | 書くだけの項目を読んだ | 説明書の RO / WO |
| `0x06010002` | Attempt to write a read-only object | 読むだけの項目に書いた | 番号の間違い |
| `0x06020000` | This object does not exist in the object directory | そのインデックスがない | 番号、機種、ファームウェア |
| `0x06040041` | The object cannot be mapped into the PDO | PDO に入れられない項目 | 説明書の「PDO マッピング」の欄 |
| `0x06040042` | The number and length of the objects to be mapped would exceed the PDO length | PDO の合計が長すぎる | 項目を減らす |
| `0x06040043` | General parameter incompatibility reason | パラメーターの組み合わせが合わない | 関係する設定 |
| `0x06040047` | Gerneral internal incompatibility in device | 装置の内部で合わない | 装置の状態 |
| `0x06060000` | Access failure due to a hardware error | ハードウェアのエラー | 装置の故障、EEPROM |
| `0x06070010` | Data type does not match, length of service parameter does not match | 型か長さが違う | `-t` の指定 |
| `0x06070012` | Data type does not match, length of service parameter too high | 長すぎる | `-t` の指定 |
| `0x06070013` | Data type does not match, length of service parameter too low | 短すぎる | `-t` の指定 |
| `0x06090011` | Subindex does not exist | そのサブインデックスがない | 0 と 1 の取り違え |
| `0x06090030` | Value range of parameter exceeded | 値が範囲の外 | 単位、上限と下限 |
| `0x06090031` | Value of parameter written too high | 値が大きすぎる | 同上 |
| `0x06090032` | Value of parameter written too low | 値が小さすぎる | 同上 |
| `0x06090036` | Maximum value is less than minimum value | 最大が最小より小さい | 書く順番 |
| `0x08000000` | General error | 一般のエラー | 装置の説明書 |
| `0x08000020` | Data cannot be transferred or stored to the application | 今は受け付けられない | 状態、保存の処理中か |
| `0x08000021` | Data cannot be transferred or stored to the application because of local control | 装置の側の操作が優先されている | パネルや設定ツールが使用中か |
| `0x08000022` | Data cannot be transferred or stored to the application because of the present device state | 今の状態では受け付けない | PREOP に下げる、サーボを切る |
| `0x08000023` | Object dictionary dynamic generation fails or no object dictionary is present | オブジェクト辞書がない | ファームウェア |

出典: IgH の [`master/fsm_coe.c`](https://gitlab.com/etherlab.org/ethercat/-/blob/4e69dfea1e11abd4664220c822cf4718776ccd7f/master/fsm_coe.c#L113-146) の表(英語は原文のまま)。日本語は、このドキュメントで付けた説明です。
