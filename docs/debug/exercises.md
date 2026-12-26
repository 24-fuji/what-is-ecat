# 練習問題

故障した仮想の装置を調べて、**原因と、次にすること**を答えます。答えは、それぞれの問題の下に折りたたんであります。

## 遊び方

```bash
cd examples/python
python3 quiz.py 1              # 対話しながら調べる
python3 quiz.py 1 --report     # 状態を一通り表示する
```

対話では、`status()`、`links()`、`counters()`、`run(100)`、`sdo(0x603F)` が使えます。構成は[実験集](labs.md#準備)と同じ 4 台で、正しい WKC は 6 です。

進め方の目安です。

1. 状況を読み、**何を最初に調べるか**を決める。
2. 結果を見て、[層](../basics/concepts.md#層で考える)を決める。
3. 原因を 1 文で書く。「〜だから、〜のはず」という形にする。
4. それを**否定できる**確認を、もう 1 つ考える。

## 問題 1

> 昨日まで動いていた。今朝から WKC が足りない。

<!-- quiz 1 -->

```text
状況: 昨日まで動いていた。今朝から WKC が足りない。
status():
  BRD で数えた台数: 3
  1001: OP         AL Status Code 0x0000 No error
  1002: OP         AL Status Code 0x0000 No error
  1003: OP         AL Status Code 0x0000 No error
  1004: 返事なし (WKC=0)
links():
  1001: DL Status 0x5A31  通信中のポート [0, 1]
  1002: DL Status 0x5A31  通信中のポート [0, 1]
  1003: DL Status 0x5611  通信中のポート [0]
  1004: 返事なし
run():
   {'WKC=3': 100} 期待値 6
   最後の周期: statusword 0x0000  位置 0  DI 0xA5
counters():
  局    CRC PHY FWD Lost(ポート 0,1) WD
  1001    0   0   0    0   0            0
  1002    0   0   0    0   0            0
  1003    0   0   0    0   1            0
  1004  返事なし
```

<details>
<summary>答え</summary>

**1003 と 1004 の間が切れている**(ケーブル、または 1004 の電源)。

- WKC が 6 → 3。減った 3 は、入出力の両方を持つ 1 台分。ドライブと一致する。
- 台数が 3。1004 が応えない。
- 1003 の通信中のポートが 0 だけ。本来は途中のスレーブなので、0 と 1 のはず。
- 1003 のポート 1 の Lost が 1。**一度はつながっていて、切れた**ことが分かる。

次にすること: 1004 の電源のランプを見る。点いていれば、間のケーブルを替える。

</details>

## 問題 2

> アプリケーションが一瞬固まった後、出力が効かなくなった。WKC は正常に見える。

<!-- quiz 2 -->

```text
状況: アプリケーションが一瞬固まった後、出力が効かなくなった。WKC は正常に見える。
status():
  BRD で数えた台数: 4
  1001: OP         AL Status Code 0x0000 No error
  1002: OP         AL Status Code 0x0000 No error
  1003: SAFEOP+ERR AL Status Code 0x001B Sync manager watchdog
  1004: SAFEOP+ERR AL Status Code 0x001B Sync manager watchdog
links():
  1001: DL Status 0x5A31  通信中のポート [0, 1]
  1002: DL Status 0x5A31  通信中のポート [0, 1]
  1003: DL Status 0x5A31  通信中のポート [0, 1]
  1004: DL Status 0x5611  通信中のポート [0]
run():
   {'WKC=6': 100} 期待値 6
   最後の周期: statusword 0x0208  位置 1000  DI 0xA5
counters():
  局    CRC PHY FWD Lost(ポート 0,1) WD
  1001    0   0   0    0   0            0
  1002    0   0   0    0   0            0
  1003    0   0   0    0   0            1
  1004    0   0   0    0   0            1
```

<details>
<summary>答え</summary>

**周期が 100 ms より長く途切れて、ウォッチドッグが働いた**。

- `0x001B` が、出力を持つ 2 台だけに出ている。出力のない 1001 と 1002 は OP のまま。
- ウォッチドッグの回数が、2 台とも 1。
- CRC も Lost も 0。線の上の問題ではない。
- 今は WKC が 6 に戻っている。落ちても、通信は続いているため。
- ドライブの statusword は `0x0208`。Fault になっている。

次にすること: アプリケーションが固まった理由を調べる([手順](op-drop.md#0x001b-のとき))。復帰は、ACK → OP → 目標を現在位置に合わせる → Fault reset → サーボを入れる、の順。

**WKC だけを見張るプログラムは、この故障を見逃します。**

</details>

## 問題 3

> ドライブだけ SAFEOP に上がらない。PDO の設定を変えた人がいるらしい。

<!-- quiz 3 -->

```text
状況: ドライブだけ SAFEOP に上がらない。PDO の設定を変えた人がいるらしい。
status():
  BRD で数えた台数: 4
  1001: SAFEOP     AL Status Code 0x0000 No error
  1002: SAFEOP     AL Status Code 0x0000 No error
  1003: SAFEOP     AL Status Code 0x0000 No error
  1004: PREOP+ERR  AL Status Code 0x001D Invalid output configuration
links():
  1001: DL Status 0x5A31  通信中のポート [0, 1]
  1002: DL Status 0x5A31  通信中のポート [0, 1]
  1003: DL Status 0x5A31  通信中のポート [0, 1]
  1004: DL Status 0x5611  通信中のポート [0]
run():
   {'WKC=3': 100} 期待値 6
   最後の周期: statusword 0x0000  位置 0  DI 0xA5
counters():
  局    CRC PHY FWD Lost(ポート 0,1) WD
  1001    0   0   0    0   0            0
  1002    0   0   0    0   0            0
  1003    0   0   0    0   0            0
  1004    0   0   0    0   0            0
```

<details>
<summary>答え</summary>

**RxPDO の項目の数が 2 に減っていて、SM2 の長さと合わない**。

- `0x001D` は、出力 (SM2) の設定の不一致。
- 対話で `sdo(0x1600, 0)` を読むと 2。本来は 4。
- 2 項目の合計は 2 + 4 = 6 バイト。SM2 は 8 バイトのまま。

次にすること: 誰の設定が正しいかを決めてから直す。マッピングを元に戻すか、SM2 の長さと、プログラムの構造体を 6 バイトに合わせる。直した後は ACK が必要。

</details>

## 問題 4

> 普段は動くが、モーターを回すとときどき周期が抜ける。

<!-- quiz 4 -->

```text
状況: 普段は動くが、モーターを回すとときどき周期が抜ける。
status():
  BRD で数えた台数: 4
  1001: OP         AL Status Code 0x0000 No error
  1002: OP         AL Status Code 0x0000 No error
  1003: OP         AL Status Code 0x0000 No error
  1004: OP         AL Status Code 0x0000 No error
links():
  1001: DL Status 0x5A31  通信中のポート [0, 1]
  1002: DL Status 0x5A31  通信中のポート [0, 1]
  1003: DL Status 0x5A31  通信中のポート [0, 1]
  1004: DL Status 0x5611  通信中のポート [0]
run():
   {'WKC=6': 96, 'タイムアウト': 4} 期待値 6
   最後の周期: statusword 0x0240  位置 1000  DI 0xA5
counters():
  局    CRC PHY FWD Lost(ポート 0,1) WD
  1001    0   0   0    0   0            0
  1002    4   4   0    0   0            0
  1003    0   0   4    0   0            0
  1004    0   0   4    0   0            0
```

<details>
<summary>答え</summary>

**1001 と 1002 の間のケーブルに、ノイズが入っている**(接触の不良も含む)。

- タイムアウトが 4 回。WKC の不足ではなく、フレームが戻っていない。
- CRC が増えたのは、1002 のポート 0 だけ。
- 1003 と 1004 は FWD だけ。前の人の印を数えた被害者。
- 「モーターを回すと」という条件が、ノイズの仮説と合う。

次にすること: カウンターを消し、モーターを止めたままと、回しながらの 2 通りで、同じ時間測る。差があれば、動力線との距離、シールド、接地を見直す。

間違えやすい点: 数が多いからと、1003 や 1004 を交換しても直りません。

</details>

## 問題 5

> 全台 OP で WKC も正しい。それなのに軸が動かない。

<!-- quiz 5 -->

```text
状況: 全台 OP で WKC も正しい。それなのに軸が動かない。
status():
  BRD で数えた台数: 4
  1001: OP         AL Status Code 0x0000 No error
  1002: OP         AL Status Code 0x0000 No error
  1003: OP         AL Status Code 0x0000 No error
  1004: OP         AL Status Code 0x0000 No error
links():
  1001: DL Status 0x5A31  通信中のポート [0, 1]
  1002: DL Status 0x5A31  通信中のポート [0, 1]
  1003: DL Status 0x5A31  通信中のポート [0, 1]
  1004: DL Status 0x5611  通信中のポート [0]
run():
   {'WKC=6': 100} 期待値 6
   最後の周期: statusword 0x0208  位置 0  DI 0xA5
counters():
  局    CRC PHY FWD Lost(ポート 0,1) WD
  1001    0   0   0    0   0            0
  1002    0   0   0    0   0            0
  1003    0   0   0    0   0            0
  1004    0   0   0    0   0            0
```

<details>
<summary>答え</summary>

**ドライブが Fault**。目標位置が急に飛んで、偏差が大きすぎると判定された。

- 通信の層 1〜4 は、全部正常。層 6 を見る。
- statusword は `0x0208`。`0x0208 & 0x4F` = `0x08` で、Fault。
- 対話で `sdo(0x603F)` を読むと `0x8611`。

次にすること: 目標が飛んだ理由を先に直す。その後、Fault reset をする。目標を現在位置に合わせてから、サーボを入れる。

理由を直さずにリセットだけを繰り返すと、同じことが起きます。

</details>

## 問題 6

> ドライブの非常停止を解除した後、台数は 4 に戻ったのに、WKC が戻らない。

<!-- quiz 6 -->

```text
状況: ドライブの非常停止を解除した後、台数は 4 に戻ったのに、WKC が戻らない。
status():
  BRD で数えた台数: 4
  1001: OP         AL Status Code 0x0000 No error
  1002: OP         AL Status Code 0x0000 No error
  1003: OP         AL Status Code 0x0000 No error
  1004: 返事なし (WKC=0)
links():
  1001: DL Status 0x5A31  通信中のポート [0, 1]
  1002: DL Status 0x5A31  通信中のポート [0, 1]
  1003: DL Status 0x5A31  通信中のポート [0, 1]
  1004: 返事なし
run():
   {'WKC=3': 100} 期待値 6
   最後の周期: statusword 0x0000  位置 0  DI 0xA5
counters():
  局    CRC PHY FWD Lost(ポート 0,1) WD
  1001    0   0   0    0   0            0
  1002    0   0   0    0   0            0
  1003    0   0   0    0   1            0
  1004  返事なし
```

<details>
<summary>答え</summary>

**ドライブの電源が一度切れて、局アドレスと設定が消えた**。

- 台数は 4。BRD は局アドレスを使わないので、数えられる。
- 1004 という番号では応えない。
- WKC は 3。ドライブの 3 が足りない。
- 1003 のポート 1 の Lost が 1。先のスレーブが、一度いなくなった。

問題 1 との違いは**台数**と、1003 の通信中のポートです。今回は、線はつながっています。

次にすること: 番号を付ける所から、設定をやり直す(SOEM なら `ecx_recover_slave()` と `ecx_reconfig_slave()`)。非常停止で制御用の電源まで切れる回路なら、主回路だけを切る形にできないか、安全の担当者と相談する。

</details>

## 紙の問題

道具を使わずに考えます。

1. LRW の期待値は 9。運転中に 6 になった。スレーブは、入出力の両方を持つドライブが 3 台だけ。何台が、どうなったと考えられるか。
2. 周期 1 ms の装置で、25 秒ごとに `0x001A` が出る。時計のずれは約何 ppm か。最初に疑うものは何か。
3. 1〜5 台目のうち、3 台目のポート 1 の CRC だけが増えた。どのケーブルが怪しいか。
4. PREOP のドライブに SDO で `0x6060` = 8 を書いた。OP にすると `0x6061` が 0 に戻る。なぜか。
5. 「たまに WKC が 0 になる」と報告された。追加で聞くことを 2 つ挙げる。

<details>
<summary>答え</summary>

1. 1 台分 (3) が減った。1 台の入出力が両方応えていない。最後の 1 台の断線や電源、または、1 台の状態が SAFEOP より下に落ちたことが考えられる。台数を数えれば区別できる。
2. $10^{-3} / 25$ = 40 ppm。水晶どうしの差の大きさなので、PC と基準の時計を合わせる処理を疑う。
3. 3 台目と 4 台目の間。ポート 1 は下流側なので、4 台目から**戻ってきた**フレームが壊れている。
4. `0x6060` が RxPDO に入っていて、プログラムが 0 を送り続けている。
5. 例:「戻ってこないのか、戻って 0 なのか(`EC_NOFRAME` か、0 か)」「同じ時刻の、全台の状態とエラーカウンター」。「時々」の間隔や、直前の動作でもよい。

</details>
