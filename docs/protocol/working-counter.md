# ワーキングカウンター (WKC)

データグラムの最後にある 2 バイトの数です。**命令を実行できたスレーブだけが**数を足します。マスターは、期待値と比べて、全員が応えたかを調べます。

## イメージ

回覧板のはんこの数です。10 人いるはずなのに 9 個しかなければ、誰か 1 人が見ていません。ただし、**誰かは書いてありません**。

## 動作

| 命令 | 読めた | 書けた | 両方できた |
|---|---|---|---|
| …RD(読む) | +1 | — | — |
| …WR(書く) | — | +1 | — |
| …RW(両方) | +1 | **+2** | +3 |
| ARMW / FRMW | +1 | +1 | — |

増えないのは、次の場合です。

- そのスレーブが命令の相手ではない
- [SyncManager](sync-manager.md) が断った(向きが違う、メールボックスが空、無効)
- [FMMU](fmmu.md) が設定されていない
- スレーブがいない、電源がない

## 期待値の計算

LRW を使う場合です。

```math
WKC = 2 \times (\text{出力を持つスレーブの数}) + (\text{入力を持つスレーブの数})
```

このリポジトリの仮想の装置で計算してみます。

| スレーブ | 出力 | 入力 | LRW での増え方 |
|---|---|---|---|
| カプラー | なし | なし | 0 |
| DI | なし | あり | 1 |
| DO | あり | なし | 2 |
| ドライブ | あり | あり | 3 |
| **合計** | 2 台 | 2 台 | **6** |

IgH も SOEM も、同じ計算をしています。

出典: [`master/datagram_pair.c` L97–L100](https://gitlab.com/etherlab.org/ethercat/-/blob/4e69dfea1e11abd4664220c822cf4718776ccd7f/master/datagram_pair.c#L97-100)

```c
// If LRW is used, output FMMUs increment the working counter by 2,
// while input FMMUs increment it by 1.
pair->expected_working_counter =
    used[EC_DIR_OUTPUT] * 2 + used[EC_DIR_INPUT];
```

出典: [`samples/ec_sample/ec_sample.c` L197–L197](https://github.com/OpenEtherCATsociety/SOEM/blob/v2.0.1/samples/ec_sample/ec_sample.c#L197-L197)

```c
expectedWKC = (group->outputsWKC * 2) + group->inputsWKC;
```

LRD と LWR に分けると、WKC は LRD が 2、LWR が 2 です。マスターの表示をそのまま比べないよう、どの命令を使っているかを確かめます。SOEM は、LWR の WKC を 2 倍して、LRW と同じ値に見せています。

数えるのは**スレーブの数**で、PDO やバイトの数ではありません。1 台が出力を何十バイト持っていても +2 です。

## WKC から犯人を絞る

「いくつ減ったか」で、候補が絞れます。仮想の装置で、期待値が 6 のときの例です。

| WKC | 減った数 | 考えられること |
|---|---|---|
| 5 | 1 | DI が応えない。または、ドライブの**入力だけ**が無効 |
| 4 | 2 | DO が応えない。または、ドライブの**出力だけ**が無効 |
| 3 | 3 | ドライブが丸ごと応えない。または DI と DO |
| 1 | 5 | DI より後ろが全部いない(断線) |
| 0 | 6 | 全員が応えない。設定の前か、論理アドレスが違う |

最後は、全台の状態を 1 台ずつ読んで決めます。[WKC が合わないとき](../debug/wkc.md)に手順があります。

## 実際の動き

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

## WKC で分からないこと

- **値が正しいか**は分かりません。古い値を返し続けるスレーブも +1 します。
- **装置が動いているか**も分かりません。CiA 402 で Fault のドライブも、WKC は正常です。
- 落ちたスレーブの WKC が減るとは限りません。SAFEOP に落ちたスレーブが出力の書き込みを受け付け続けるかは、実装で違います。**WKC と状態の両方**を見張ってください。

## 内部コード

読み方は[「内部コード」の読み方](../basics/prerequisites.md#内部コードの読み方)で説明しています。IgH の `ecrt_domain_state()` は、次の 3 つに分けて返します。

出典: [`master/domain.c` L691–L699](https://gitlab.com/etherlab.org/ethercat/-/blob/4e69dfea1e11abd4664220c822cf4718776ccd7f/master/domain.c#L691-699)

```c
if (wc) {
    if (wc == domain->expected_working_counter) {
        state->wc_state = EC_WC_COMPLETE;
    } else {
        state->wc_state = EC_WC_INCOMPLETE;
    }
} else {
    state->wc_state = EC_WC_ZERO;
}
```

`EC_WC_ZERO` には、「全員が応えない」と「フレームが戻らない」の両方が含まれます。どちらかは、カーネルのログの `TIMED OUT` の有無で見分けます。

## 発展

- WKC が合わない周期の入力は、使わないのが基本です。応えなかったスレーブの場所には、**マスターが送ったときの値(前回の値や 0)がそのまま**残っています。「急に位置が 0 になった」の原因になります。
- 1 周期だけの不一致ですぐ止めるか、何回続いたら止めるかは、装置の危険さで決めます。SOEM のサンプルは、3 回続くと調べ始めます。
- 大きな装置では、グループ(IgH のドメイン)を分けると、WKC から犯人を絞りやすくなります。
