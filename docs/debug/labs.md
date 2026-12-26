# 実験集

**実機なしで**不具合を起こし、マスターからどう見えるかを観察します。Python 3 だけで動きます。

## 準備

```bash
cd examples/python
python3 labs.py 1        # 実験 1 だけ
python3 labs.py all      # 全部
```

中身は、仮想のスレーブ 4 台です。

| 位置 | 局番号 | 名前 | 出力 | 入力 | LRW での WKC |
|---|---|---|---|---|---|
| 0 | 1001 | SIM-COUPLER | — | — | 0 |
| 1 | 1002 | SIM-DI8 | — | 1 バイト | 1 |
| 2 | 1003 | SIM-DO8 | 1 バイト | — | 2 |
| 3 | 1004 | SIM-DRIVE | 8 バイト | 8 バイト | 3 |

局番号は 16 進です。

> 実験 1〜9 は、時計もシミュレーションの中のものです。何度実行しても同じ結果になり、PC の速さに左右されません。仮想スレーブは、学習に必要な部分だけを作ったものです。[本物との違い](#本物との違い)も読んでください。

**結果を見る前に、予想を書く**ことを勧めます。予想が外れた所が、理解の足りない所です。

## 実験 1: フレームの中身を見る

「AL Status を読む」というフレームを、`BRD` で送ります。戻ったとき、どのバイトが変わるでしょうか。

<!-- labs 1 -->

```text
== 実験 1: フレームの中身を見る ==
  送ったフレーム: ff ff ff ff ff ff 02 00 00 00 00 01 88 a4 0e 10 07 00 00 00 30 01 02 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00
  戻ったフレーム: ff ff ff ff ff ff 02 00 00 00 00 01 88 a4 0e 10 07 00 04 00 30 01 02 00 00 00 01 00 04 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00
  違うバイトの位置: [18, 26, 28]
```

変わったのは 3 か所です。[フレームの構造](../protocol/frame.md)と見比べます。

| 位置 | 変化 | 意味 |
|---|---|---|
| 18 | `00` → `04` | アドレスの欄。通ったスレーブの数だけ増えた |
| 26 | `00` → `01` | 読んだデータ。INIT = 1 |
| 28 | `00` → `04` | WKC。4 台が応えた |

**やってみよう**: 1 台だけを PREOP にすると、26 番目は何になるでしょうか(4 台の OR です)。

## 実験 2: WKC を数える

命令によって、WKC の増え方が違うことを確かめます。

<!-- labs 2 -->

```text
== 実験 2: WKC を数える ==
  LRW: WKC = 6
  LRD: WKC = 2
  LWR: WKC = 2
  存在しない局 1099 を読む: WKC = 0
  ドライブの入力の FMMU を外した LRW: WKC = 5 (期待値 6)
  全部のフレームが消える: 例外 Timeout (フレームが戻らない)。WKC は存在しない
```

最後の行に注目します。**WKC = 0** と **戻らない**は、別のことです。前者は「一周したが、誰も応えなかった」、後者は「一周していない」です。

## 実験 3: 起動の失敗を読む

ドライブを、わざと間違えて起動します。

<!-- labs 3 -->

```text
== 実験 3: 起動の失敗を読む ==
  1004: INIT+ERR   AL Status Code 0x0011 Invalid requested state change  INIT から OP へ飛ばした
  1004: INIT+ERR   AL Status Code 0x0011 Invalid requested state change  ACK なしで PREOP を要求した (無視される)
  1004: INIT+ERR   AL Status Code 0x0016 Invalid mailbox configuration  ACK 付き。今度はメールボックスの SM が未設定
  1004: PREOP      AL Status Code 0x0000 No error  SM0 と SM1 を設定した
  1004: PREOP+ERR  AL Status Code 0x001D Invalid output configuration  SM2 の長さを 6 にした (正しくは 8)
  1004: SAFEOP     AL Status Code 0x0000 No error  SM2 と SM3 を直した
```

- 2 行目: エラーの間は、確認 (ACK) しないと、次の要求が無視されます。前の番号が残っているので、「ACK したつもり」だと原因を見誤ります。
- 3 行目: 番号が `0x0011` から `0x0016` に**変わった**のは、前に進んだ証拠です。

## 実験 4: SDO と PDO マッピング

<!-- labs 4 -->

```text
== 実験 4: SDO と PDO マッピング ==
  INIT で SDO を読む: メールボックスの返事がない
  0x1018:01 (ベンダー ID): ee ee ff ff
  0x1008:00 (名前): SIM-DRIVE
  存在しない 0x5000: SDO abort 0x06020000
  存在しない 0x1018:09: SDO abort 0x06090011
  読むだけの 0x6041 に書く: SDO abort 0x06010002
  1 バイトの 0x6060 に 2 バイト書く: SDO abort 0x06070012
  --- RxPDO に 0x60FF (目標速度) を足す ---
  1004: PREOP+ERR  AL Status Code 0x001D Invalid output configuration  PDO は 12 バイトになったが、SM2 は 8 のまま
  1004: SAFEOP     AL Status Code 0x0000 No error  SM2 を 12 にした
  SAFEOP でマッピングを変える: SDO abort 0x08000022
```

最初の行だけは「返事がない」で、ほかは「断られた」です。[この違い](../data/sdo.md#動作)で、次の手が変わります。

## 実験 5: ウォッチドッグ

<!-- labs 5 -->

```text
== 実験 5: ウォッチドッグ ==
  1004: OP         AL Status Code 0x0000 No error  出力を 50 ms 送らなかった
  1004: OP         AL Status Code 0x0000 No error  出力を 90 ms 送らなかった
  1004: SAFEOP+ERR AL Status Code 0x001B Sync manager watchdog  出力を 150 ms 送らなかった
  0x0442 (ウォッチドッグの回数): 1
  LRW の WKC = 6 (SAFEOP に落ちても、この仮想スレーブでは減らない)
  1004: SAFEOP     AL Status Code 0x0000 No error  確認 (ACK) した
  1004: OP         AL Status Code 0x0000 No error  OP を要求した
  1003: SAFEOP+ERR AL Status Code 0x001B Sync manager watchdog  DO も同時に落ちていた
```

100 ms の設定なので、90 ms では落ちず、150 ms で落ちました。WKC は 6 のままです。

**やってみよう**: `ecat_sim.py` のウォッチドッグの値は、どのレジスターに書いてあるでしょうか。10 ms に変えると、何行目から変わるでしょうか。

## 実験 6: 断線の場所を探す

2 台目と 3 台目の間のケーブルを抜きます。

<!-- labs 6 -->

```text
== 実験 6: 断線の場所を探す ==
  正常: WKC = 6  台数 = 4
  断線: WKC = 1  台数 = 2
  1001: DL Status 0x5A31  通信中のポート 01--  Lost Link 00 00 00 00
  1002: DL Status 0x5611  通信中のポート 0---  Lost Link 00 01 00 00
  1003: 返事なし
  1004: 返事なし
  ケーブルを戻した。台数 = 4
  1003: SAFEOP+ERR AL Status Code 0x001B Sync manager watchdog
  1004: SAFEOP+ERR AL Status Code 0x001B Sync manager watchdog
  電源ごと切れて戻った。台数 = 4
  1003: 返事なし (WKC=0)  局アドレスが消えたので、番号で呼べない
  1004: 返事なし (WKC=0)  局アドレスが消えたので、番号で呼べない
  位置 2 の局アドレス: 0 (WKC=1)
```

推理の順番です。

1. 台数が 4 → 2。3 台目から先がいない。
2. 1002 の通信中のポートが 0 だけ。**1002 の OUT 側**が切れている。
3. Lost Link も、1002 のポート 1 だけが増えた。

後半は、同じ「台数が 4 に戻った」でも、2 種類あることを示します。

| | ケーブルだけ | 電源ごと |
|---|---|---|
| 局アドレス | 残る | **消える** |
| 状態 | SAFEOP + ERROR | INIT |
| 復帰の方法 | ACK して OP を要求 | 番号を付ける所からやり直し |

## 実験 7: ノイズの場所を探す

2 台目と 3 台目の間に、ノイズを入れます。

<!-- labs 7 -->

```text
== 実験 7: ノイズの場所を探す ==
  1000 周期のうち、戻らなかったフレーム: 53
  局    CRC PHY FWD (ポート 0)
  1001    0   0   0
  1002    0   0   0
  1003   53  53   0
  1004    0   0  53
```

3 台目が**最初に**壊れたフレームに気づき、印を付けました。4 台目は、印の付いたフレームを数えただけです。

**やってみよう**: `labs.py` の、ノイズを入れる場所を 3 台目と 4 台目の間に変えます。どの数が増えるか、予想してから実行してください。

## 実験 8: ドライブを動かす

<!-- labs 8 -->

```text
== 実験 8: ドライブを動かす ==
  control 0x0000 -> status 0x0240 位置   1000  Switch on disabled
  control 0x000F -> status 0x0240 位置   1000  いきなり 0x0F: 進まない
  control 0x0006 -> status 0x0221 位置   1000  Ready to switch on
  control 0x0007 -> status 0x0223 位置   1000  Switched on
  control 0x000F -> status 0x0227 位置   1000  Operation enabled
  control 0x000F -> status 0x0227 位置   1100  目標を 100 ずつ動かす
  control 0x000F -> status 0x0227 位置   1200  目標を 100 ずつ動かす
  control 0x000F -> status 0x0227 位置   1300  目標を 100 ずつ動かす
  control 0x000F -> status 0x0208 位置   1300  目標を急に飛ばした: Fault
  0x603F (エラーコード): 0x8611
  control 0x0006 -> status 0x0208 位置   1300  0x06 に戻しても Fault のまま
  control 0x0080 -> status 0x0240 位置   1300  Fault reset (ビット 7 の立ち上がり)
```

[CiA 402 の状態遷移の図](../cia402/README.md)を見ながら、1 行ずつたどってください。

## 実験 9: 時計のずれと FRMW

<!-- labs 9 -->

```text
== 実験 9: 時計のずれと FRMW ==
  3 秒後のずれ (FRMW なし): +90.30 us, -60.20 us, +150.50 us  最大 150.50 us
  3 秒後のずれ (FRMW あり): +0.30 us, -0.20 us, +0.50 us  最大 0.50 us
```

30 ppm の時計は、1 秒で 30 µs、3 秒で 90 µs ずれます。計算どおりです。

## 本物のマスターとつなぐ

仮想のスレーブを、仮想の NIC につないで、**本物のマスター (SOEM)** から動かせます。管理者の権限は不要です(`unshare` で、隔離したネットワークを作ります)。

```bash
cd examples/python
./run_virtual.sh /path/to/slaveinfo veth0 -map
SIM_ARGS="--noise 2:0.01"          ./run_virtual.sh /path/to/ecat_diag veth0 3
SIM_ARGS="--unplug 1@5 --replug 7" ./run_virtual.sh /path/to/ec_sample veth0
SIM_ARGS="--dc-required"           ./run_virtual.sh /path/to/ec_sample veth0
```

| `SIM_ARGS` | 起こす不具合 |
|---|---|
| `--loss 0.01` | 1 % のフレームが消える。カウンターには残らない |
| `--noise 2:0.01` | 位置 2 の入口で、1 % のフレームが壊れる |
| `--unplug 1@5 --replug 7` | 5 秒後に位置 1 の後ろが切れ、7 秒後に戻る |
| `--dc-required` | ドライブが、DC の設定なしでは SAFEOP に上がらない |

SOEM の用意は [SOEM を使う](../master/soem.md)にあります。Ubuntu 24.04 などで `unshare` が断られる場合は、ユーザー名前空間の制限が原因です。`sudo` で同じ構成を作るか、管理者に相談してください。

## 本物との違い

仮想スレーブを信じすぎないために、違う点を挙げます。

- 時刻: 本物の ESC の通過は 1 µs 以下です。仮想スレーブは、Python の速さで応えます。
- DC: 時計の合わせ方は、簡単な計算に置き換えています。
- ウォッチドッグで落ちたときの WKC、電源投入直後の値、エラーのときの細かい動きは、装置によって違います。
- 分岐、冗長化、EoE、FoE には対応していません。

## 次に

[練習問題](exercises.md)で、何が起きたか分からない状態から、原因を当ててみてください。
