# レジスター一覧

デバッグでよく読む、ESC のレジスターです。1 バイトより大きい値は、小さい桁が先に並びます(リトルエンディアン)。

```bash
ethercat reg_read -p <位置> -t uint16 0x0130
```

## 識別とリンク

| 番地 | バイト | 名前 | 見方 |
|---|---|---|---|
| `0x0000` | 1 | Type | ESC の種類 |
| `0x0004` | 1 | FMMU の数 | |
| `0x0005` | 1 | SM の数 | |
| `0x0010` | 2 | 局アドレス | 0 なら、電源が入ってからまだ付けられていない |
| `0x0012` | 2 | 別名 | EEPROM の値 |
| `0x0110` | 2 | DL Status | [リンクの読み方](../debug/link.md#dl-status-0x0110-の読み方) |

## 状態

| 番地 | バイト | 名前 | 見方 |
|---|---|---|---|
| `0x0120` | 2 | AL Control | 要求。ビット 4 が ACK |
| `0x0130` | 2 | AL Status | 下位 4 ビットが状態、ビット 4 がエラー |
| `0x0134` | 2 | AL Status Code | [理由の番号](al-status-codes.md) |

| 値 | 状態 | エラー付き |
|---|---|---|
| 1 | INIT | `0x11` |
| 2 | PREOP | `0x12` |
| 3 | BOOT | `0x13` |
| 4 | SAFEOP | `0x14` |
| 8 | OP | `0x18` |

## エラーカウンター

1 バイトずつで、255 で止まります。書くと消えます。

| 番地 | 名前 | 意味 |
|---|---|---|
| `0x0300`、`2`、`4`、`6` | ポート 0〜3 の無効なフレーム | ここで見つけた CRC エラーなど |
| `0x0301`、`3`、`5`、`7` | ポート 0〜3 の受信エラー | 信号の異常。フレームの外のものも数える |
| `0x0308`〜`0x030B` | ポート 0〜3 の転送されたエラー | 前のスレーブが印を付けていた |
| `0x030C` | 処理ユニットのエラー | データを処理する部分を通った、壊れたフレーム |
| `0x030D` | PDI のエラー | 装置の中の、ESC とマイコンの間 |
| `0x0310`〜`0x0313` | ポート 0〜3 の Lost Link | リンクが切れた回数 |

`0x030D` だけが増えるなら、ケーブルではなく、装置の内部の問題です。

> SOEM は、`ecx_config_init()` の中でカウンターを消します。**SOEM のプログラムを起動すると、それまでの記録は失われます**。先に `ethercat crc` などで読むか、プログラムを動かしたまま読んでください。

出典: [`src/ec_config.c` L97–L104](https://github.com/OpenEtherCATsociety/SOEM/blob/v2.0.1/src/ec_config.c#L97-L104)

```c
ecx_BWR(&context->port, 0x0000, ECT_REG_DLPORT, sizeof(b), &b, EC_TIMEOUTRET3); /* deact loop manual */
w = htoes(0x0004);
ecx_BWR(&context->port, 0x0000, ECT_REG_IRQMASK, sizeof(w), &w, EC_TIMEOUTRET3); /* set IRQ mask */
ecx_BWR(&context->port, 0x0000, ECT_REG_RXERR, 8, &zbuf, EC_TIMEOUTRET3);        /* reset CRC counters */
ecx_BWR(&context->port, 0x0000, ECT_REG_FMMU0, 16 * 3, &zbuf, EC_TIMEOUTRET3);   /* reset FMMU's */
ecx_BWR(&context->port, 0x0000, ECT_REG_SM0, 8 * 4, &zbuf, EC_TIMEOUTRET3);      /* reset SyncM */
b = 0x00;
ecx_BWR(&context->port, 0x0000, ECT_REG_DCSYNCACT, sizeof(b), &b, EC_TIMEOUTRET3); /* reset activation register */
```

## ウォッチドッグ

| 番地 | バイト | 名前 | 見方 |
|---|---|---|---|
| `0x0400` | 2 | 分周 | よくある値は 2498(1 目盛り 100 µs) |
| `0x0410` | 2 | PDI の時間 | |
| `0x0420` | 2 | プロセスデータの時間 | よくある値は 1000(100 ms) |
| `0x0440` | 2 | 状態 | ビット 0 が 0 なら、時間切れ |
| `0x0442` | 1 | 時間切れの回数 | [ウォッチドッグ](../state/watchdog.md) |
| `0x0443` | 1 | PDI の時間切れの回数 | |

## FMMU と SM

| 番地 | バイト | 名前 |
|---|---|---|
| `0x0600` + 16n | 16 | FMMU n。[中身](../protocol/fmmu.md) |
| `0x0800` + 8n | 8 | SM n。[中身](../protocol/sync-manager.md) |

SM の 8 バイトの並びです。

| 位置 | 内容 |
|---|---|
| +0〜1 | 開始の場所 |
| +2〜3 | 長さ |
| +4 | 制御。ビット 6 がウォッチドッグの使用 |
| +5 | 状態。ビット 3 が、メールボックスにデータあり |
| +6 | ビット 0 が有効 |
| +7 | ビット 0 が 1 なら、装置の側が閉じている |

## 分散クロック

| 番地 | バイト | 名前 | 見方 |
|---|---|---|---|
| `0x0900` | 4×4 | 受信時刻 | 遅れを測るときに使う |
| `0x0910` | 8 | システム時刻 | 基準と合わせた時刻 [ns] |
| `0x0920` | 8 | ずれの補正 | |
| `0x0928` | 4 | 伝わる遅れ | [ns] |
| `0x092C` | 4 | 時計の差 | ビット 31 は向き、残りが [ns] |
| `0x0980` | 1 | 誰が使うか | |
| `0x0981` | 1 | 動作の設定 | ビット 0: 有効、1: SYNC0、2: SYNC1 |
| `0x0990` | 8 | 開始時刻、次の SYNC0 | |
| `0x09A0` | 4 | SYNC0 の周期 | [ns] |
| `0x09A4` | 4 | SYNC1 の時間 | [ns] |

## EEPROM

| 番地 | バイト | 名前 | 見方 |
|---|---|---|---|
| `0x0500` | 1 | 誰が使うか | ビット 0 が 1 なら装置の側 |
| `0x0502` | 2 | 制御と状態 | ビット 15 が処理中。ビット 11〜14 がエラー |

## 出典

エラーカウンターの意味は、Beckhoff の ESC データシート(Section I の、エラーカウンターの表)を確認しました。ほかの番地は、SOEM の [`ec_type.h`](https://github.com/OpenEtherCATsociety/SOEM/blob/v2.0.1/include/soem/ec_type.h)、IgH のソース、Wireshark の解析部と合わせています。ESC の種類によっては、一部がありません。
