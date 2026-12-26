# ethercat コマンド

IgH に付いてくる、診断用のコマンドです。アプリケーションが動いている最中でも使えます。

## 目的別

| 知りたいこと | コマンド |
|---|---|
| 何台見つかっているか、状態は | `ethercat slaves` |
| リンク、失われたフレーム | `ethercat master` |
| ケーブルの不良の場所 | `ethercat crc` |
| 設定と実物が合っているか | `ethercat config` |
| WKC | `ethercat domains` |
| PDO の並び | `ethercat pdos -p 0` |
| 識別番号、対応している機能 | `ethercat slaves -v -p 0` |
| パラメーターの値 | `ethercat upload -p 0 -t uint16 0x603F 0` |
| レジスターの値 | `ethercat reg_read -p 0 -t uint16 0x0134` |
| つながり方の図 | `ethercat graph \| dot -Tsvg > bus.svg` |
| コマンドとライブラリーの版 | `ethercat version` |

`-p` は位置で、**0 から**数えます。短く `ethercat sl` のように略せます。

## 状態の一覧

`ethercat slaves` の表示の例です(コマンドのヘルプから)。

```text
1  5555:0  PREOP  +  EL3162 2C. Ana. Input 0-10V
|  |    |  |      |  \- 名前。なければベンダー ID と製品コード
|  |    |  |      \- '+' は正常、'E' はスキャンか設定の失敗
|  |    |  \- 状態
|  |    \- 別名からの相対位置
|  \- 別名
\- 位置
```

アプリケーションが動いていないとき、全台が `PREOP` なのは**正常**です。IgH は、使われるまで OP に上げません。

## 設定と実物を比べる

アプリケーションの実行中に `ethercat config` を使います。

```text
1001:0  0x0000003b/0x02010000  3  OP
|       |                      |  \- 状態。'-' ならつながっていない
|       |                      \- 実物の位置。'-' なら、合うものがない
|       \- 期待するベンダー ID / 製品コード
\- 別名と相対位置
```

3 列目と 4 列目が `-` なら、プログラムの位置か識別番号が間違っています。WKC が最初から合わないときに、最初に見るコマンドです。

## エラーカウンター

```bash
ethercat crc           # 見る
ethercat crc reset     # 0 に戻す
```

```text
   |Port 0         |Port 1         |...
   |CRC PHY FWD NXT|CRC PHY FWD NXT|...
```

| 列 | レジスター | 意味 |
|---|---|---|
| CRC | `0x300` `0x302` … | このポートで**最初に見つけた**壊れたフレーム |
| PHY | `0x301` `0x303` … | 信号のレベルでの異常 |
| FWD | `0x308` … | 前のスレーブが、もう「壊れている」と印を付けたフレーム |
| NXT | — | その先につながっているスレーブ |

読み方は[リンクの不具合](../debug/link.md)で説明します。

> `crc` は、比較的新しい版のコマンドです。なければ `ethercat reg_read -p 0 0x0300 20` で同じ範囲を読めます。

## 失われたフレーム

`ethercat master` の、次の行を見ます。

| 行 | 意味 |
|---|---|
| `Phase` | `Idle` は待機、`Operation` はアプリケーションが使用中 |
| `Link` | `UP` か |
| `Lost frames` | 送ったのに戻らなかった数の合計 |
| `Loss rate [1/s]`、`Frame loss [%]` | 今も失われているか。3 つの数は、長さの違う平均 |
| `Reference clock` | DC の基準のスレーブ |

`Lost frames` の合計は、ケーブルを抜いた過去の分も含みます。**今も増えているか**を見ます。

## レジスターを読む

```bash
ethercat reg_read -p 0 -t uint16 0x0130    # AL Status
ethercat reg_read -p 0 -t uint16 0x0134    # AL Status Code
ethercat reg_read -p 0 -t uint16 0x0110    # DL Status
ethercat reg_read -p 0 -t uint8  0x0442    # ウォッチドッグの回数
ethercat reg_read -p 0 0x0800 32           # SM0〜SM3 の設定
```

番地の意味は[レジスター一覧](../reference/registers.md)にあります。

## 気をつけて使うコマンド

| コマンド | 理由 |
|---|---|
| `states` | 動いている装置の状態を下げると、モーターが止まる |
| `download` | 値がすぐ効く。運転中のゲインや単位の変更は危険 |
| `reg_write` | ESC の設定を直接変える。マスターの認識と食い違う |
| `sii_write`、`alias` | EEPROM を書き換える。失敗すると、装置が認識されなくなる |
| `foe_write` | ファームウェアを書き換えることがある |

迷ったら、**読むだけのコマンド**(`slaves`、`master`、`crc`、`config`、`domains`、`pdos`、`upload`、`reg_read`)から始めます。
