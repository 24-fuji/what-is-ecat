# 状態と起動

スレーブは、**通信の準備がどこまで済んだか**を表す状態を持ちます。`INIT`、`PREOP`、`SAFEOP`、`OP` と、更新用の `BOOT` です。状態の管理全体を ESM (EtherCAT State Machine) と呼びます。

## イメージ

飛行機の出発準備です。電源を入れ (INIT)、管制と話し (PREOP)、計器を確かめ (SAFEOP)、離陸します (OP)。1 つでも点検に失敗すれば、次へ進めません。

![EtherCAT の状態](../images/state/esm.png)

## 一覧

| ページ | 内容 |
|---|---|
| このページ | 状態の意味と、変え方 |
| [起動の順序](startup-sequence.md) | マスターが各段階で何を設定するか |
| [ウォッチドッグ](watchdog.md) | 通信が切れたときに止まる仕組み |
| [AL Status Code 一覧](../reference/al-status-codes.md) | 上がれなかった理由の番号 |

## 動作

| 値 | 状態 | メールボックス | 入力 | 出力 |
|---|---|---|---|---|
| 1 | `INIT` | × | × | × |
| 2 | `PREOP` | ○ | × | × |
| 3 | `BOOT` | FoE だけ | × | × |
| 4 | `SAFEOP` | ○ | ○ | 安全な値 |
| 8 | `OP` | ○ | ○ | ○ |

### 3 つのレジスター

| 番地 | 名前 | 向き | 内容 |
|---|---|---|---|
| `0x0120` | AL Control | マスター → スレーブ | 希望する状態。ビット 4 は「エラーを確認した」(ACK) |
| `0x0130` | AL Status | スレーブ → マスター | 今の状態。**ビット 4 はエラー** |
| `0x0134` | AL Status Code | スレーブ → マスター | エラーの理由 |

AL Status が `0x14` なら、`0x10`(エラー)+ `4` (SAFEOP) です。「SAFEOP にいて、エラーを知らせている」と読みます。

### エラーは、確認するまで残る

エラーが立ったスレーブは、マスターが確認 (ACK) するまで、次の要求を受け付けません。確認するときは、希望の状態に `0x10` を足して書きます。

| やること | AL Control に書く値 |
|---|---|
| SAFEOP でエラーを確認する | `0x14` |
| その後、OP を要求する | `0x08` |

**確認の前に、AL Status Code を記録してください**。消した後では、理由が分からなくなります。

## 実際の動き

仮想のドライブを、わざと間違えながら起動した記録です。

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

2 行目に注目してください。正しい要求でも、ACK がないので無視されました。

## 状態を見る

| マスター | 方法 |
|---|---|
| IgH | `ethercat slaves`。変えるときは `ethercat states -p 0 PREOP` |
| SOEM | `ecx_readstate()` の後、`slavelist[i].state` と `ALstatuscode` |
| どちらでも | `0x0130` から 6 バイト読む |

`ethercat slaves` の出力です。

```text
1  5555:0  PREOP  +  EL3162 2C. Ana. Input 0-10V
```

左から、位置、別名:相対位置、状態、フラグ、名前です。フラグの `E` は「スキャンか設定に失敗した」という意味です。

## 注意点

- 「OP を要求した」ことと「OP になった」ことは別です。要求の後、必ず読み返します。
- 上がるときは 1 段ずつです。INIT から OP を直接要求すると、`0x0011` になります。SOEM や IgH を使う場合は、IgH では順に進めてくれますが、SOEM では自分で進めます。
- **状態を上げる判断をするのは、装置のプログラム**です。要求しても状態もエラーも変わらないなら、装置のプログラムが動いていない可能性があります。
- PREOP には上がるのに SDO が通らないなら、メールボックスの大きさや、装置側の処理を疑います。

## 発展

状態は、要求しなくても下がります。ウォッチドッグ、同期エラー、装置内部の異常などです。だから、**運転中も周期的に状態を読む**必要があります。IgH は、マスターの状態機械が自動で読み、`Slave states on main device: …` と記録します。SOEM では、別のスレッドで見張る作りがサンプル (`ecatcheck`) にあります。
