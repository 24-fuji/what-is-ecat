# what-is-ecat

**EtherCAT を、自分でデバッグできるようになるための日本語ドキュメント**です。

> 🤖 このドキュメントは AI(Claude Opus 5.6)が生成したものです。
> 最終更新日: 2026-12-26

EtherCAT は、ロボットのモーターやセンサーを、1 本のケーブルで高速につなぐ通信です。動いているときは簡単ですが、動かないときに「どこを見ればよいか」が分かりにくい、という難しさがあります。

このドキュメントは、仕組みの説明だけで終わらず、**症状から原因の場所を絞る手順**と、**実機なしで故障を体験できる仮想スレーブ**を用意しています。

![最初の切り分け](docs/images/debug/flow.png)

## 今すぐ困っている人へ

1. [最初の 3 分の確認](docs/debug/README.md#3-分でする最初の確認)で、今の状態を保存する
2. [症状とエラーの逆引き](docs/reference/troubleshooting.md)から、当てはまる行を探す

## 読む人と読み方

| あなたは | 読む順番 |
|---|---|
| はじめて触る | [前提知識](docs/basics/prerequisites.md) → [EtherCAT の基本](docs/basics/README.md) → [考え方](docs/basics/concepts.md) → [実験集](docs/debug/labs.md) |
| 動かしたことはあるが、不具合で困る | [考え方](docs/basics/concepts.md) → [デバッグの進め方](docs/debug/README.md) → [練習問題](docs/debug/exercises.md) |
| 制御や同期を深く知りたい | [周期・遅れ・制御](docs/basics/theory.md) → [分散クロック](docs/dc/README.md) → [ずらす時間](docs/dc/tuning.md) |
| ROS 2 で使っている | [考え方](docs/basics/concepts.md) → [ROS 2 で使う](docs/master/ros2.md) → [デバッグの進め方](docs/debug/README.md) |

目標は、[練習問題](docs/debug/exercises.md)の 6 問を、答えを見ずに解けることです。

## 目次

### 基礎

| ページ | 内容 |
|---|---|
| [EtherCAT の基本](docs/basics/README.md) | 全体のあらまし |
| [前提知識](docs/basics/prerequisites.md) | 16 進数、ビットマスク、Linux のネットワーク |
| [考え方と全体像](docs/basics/concepts.md) | デバッグに必要な 6 つの考え方、6 つの層 |
| [周期・遅れ・制御の関係](docs/basics/theory.md) | 計算と制御理論(発展) |

### 仕組み

| 分類 | ページ |
|---|---|
| [プロトコル](docs/protocol/README.md) | [フレーム](docs/protocol/frame.md)、[命令とアドレス](docs/protocol/commands.md)、[ワーキングカウンター](docs/protocol/working-counter.md)、[SyncManager](docs/protocol/sync-manager.md)、[FMMU](docs/protocol/fmmu.md) |
| [状態と起動](docs/state/README.md) | [起動の順番](docs/state/startup-sequence.md)、[ウォッチドッグ](docs/state/watchdog.md) |
| [データの種類](docs/data/README.md) | [PDO](docs/data/pdo.md)、[SDO](docs/data/sdo.md)、[SII と ESI](docs/data/sii-and-esi.md)、[そのほかのメールボックス](docs/data/mailbox-protocols.md) |
| [分散クロック](docs/dc/README.md) | [同期モード](docs/dc/sync-modes.md)、[マスターとの同期とずらす時間](docs/dc/tuning.md) |
| [CiA 402](docs/cia402/README.md) | [モードと単位](docs/cia402/modes.md) |

### マスター

| ページ | 内容 |
|---|---|
| [選び方](docs/master/README.md) | IgH と SOEM の違い |
| [IgH を使う](docs/master/igh.md) | 導入、ログ、周期のプログラム |
| [ethercat コマンド](docs/master/ethercat-command.md) | 目的別の使い方 |
| [SOEM を使う](docs/master/soem.md) | 導入、診断プログラム |
| [リアルタイム設定](docs/master/realtime.md) | 周期の揺れを測り、減らす |
| [ROS 2 で使う](docs/master/ros2.md) | `ethercat_driver_ros2` でつまずく点 |

### デバッグ

| ページ | 使う場面 |
|---|---|
| [デバッグの進め方](docs/debug/README.md) | 手順の全体。**まずここから** |
| [リンクの不具合](docs/debug/link.md) | 見つからない、台数が足りない、フレームが失われる |
| [起動の失敗](docs/debug/startup.md) | OP まで上がらない |
| [運転中に状態が落ちる](docs/debug/op-drop.md) | 突然 SAFEOP になる |
| [WKC が合わない](docs/debug/wkc.md) | 期待値より少ない |
| [周期と時刻の不具合](docs/debug/timing.md) | 同期エラー、一定の間隔で起きる異常 |
| [ドライブが動かない](docs/debug/drive.md) | OP なのに、モーターが動かない |
| [通信を記録して読む](docs/debug/capture.md) | Wireshark、`ecat_decode.py` |
| [実験集](docs/debug/labs.md) | 実機なしで故障を観察する |
| [練習問題](docs/debug/exercises.md) | 故障当てクイズ |

### リファレンス

| ページ | 内容 |
|---|---|
| [症状とエラーの逆引き](docs/reference/troubleshooting.md) | 症状から探す |
| [AL Status Code](docs/reference/al-status-codes.md) | 状態の変更に失敗した理由 |
| [SDO abort コード](docs/reference/sdo-abort-codes.md) | SDO が断られた理由 |
| [IgH のログ一覧](docs/reference/igh-messages.md) | `dmesg` の文章の意味 |
| [レジスター一覧](docs/reference/registers.md) | よく読む番地 |
| [用語集](docs/reference/glossary.md) | 言葉の意味 |
| [公式文書と実装の違い](docs/reference/doc-vs-implementation.md) | 思い込みやすい点 |

## サンプル

| 場所 | 内容 | 必要なもの |
|---|---|---|
| [`examples/python/labs.py`](examples/python/labs.py) | 実験 1〜9 | Python 3 だけ |
| [`examples/python/quiz.py`](examples/python/quiz.py) | 故障当てクイズ | Python 3 だけ |
| [`examples/python/ecat_sim.py`](examples/python/ecat_sim.py) | 仮想スレーブ。本物のマスターからつなげる | Linux |
| [`examples/python/ecat_decode.py`](examples/python/ecat_decode.py) | 通信の記録を文字にする | Python 3 だけ |
| [`examples/soem/ecat_diag`](examples/soem/ecat_diag/ecat_diag.c) | 状態とエラーカウンターの一覧 | SOEM 2.0.1 |
| [`examples/igh/cyclic`](examples/igh/cyclic/main.c) | 周期通信の最小の形 | IgH |
| [`examples/ros2/cia402_drive.yaml`](examples/ros2/cia402_drive.yaml) | ドライブの設定の例 | ethercat_driver_ros2 |

```bash
cd examples/python
python3 labs.py 1
python3 quiz.py 1
```

## 対象のバージョン

| ソフトウェア | 版 |
|---|---|
| SOEM | 2.0.1 |
| IgH EtherCAT Master | 1.6.14(`4e69dfe`) |
| ethercat_driver_ros2 | 2.0.0(`fb02989`) |

## 内容の確かめ方

| 方法 | 対象 |
|---|---|
| **実行して確かめた** | 実験 1〜9、問題 1〜6、`ecat_decode.py`。SOEM のサンプルと `ecat_diag` を、仮想スレーブにつないで実行 |
| コンパイルだけ | IgH のサンプル |
| ソースを読んだだけ | IgH と ethercat_driver_ros2 の動作 |
| 公開資料で確認 | エラーカウンター、ウォッチドッグの計算、同期モード(Beckhoff の資料) |
| 一般的な知識で書いた | ドライブの個別の挙動、ランプの意味、対策の一部 |

**実機では、どれも確かめていません**。仮想スレーブは、学習用に簡単にしたものです。ETG の規格書は会員向けのため、参照していません。装置の仕様は、必ずメーカーの説明書で確かめてください。

モーターを動かす作業では、[安全のために](docs/debug/README.md#安全のために)を先に読んでください。

## 出典とライセンス

引用したソースのライセンスは、[リファレンス](docs/reference/README.md#ライセンス)にまとめています。引用には、版を固定した URL と行番号を付けています。
