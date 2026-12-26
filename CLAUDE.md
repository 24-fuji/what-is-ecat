# CLAUDE.md

EtherCAT の**日本語ドキュメント**。このファイルは、次回以降の更新のための決まりと手順。

## 依頼者の方針

- 目標は、読者が**自力でデバッグできる**くらいに理解を深めること。仕組みの説明は、「だから、どこを見れば原因が分かるか」につなげる。
- 構成は [what-is-BT](https://github.com/24-fuji/what-is-BT) に合わせる。分類ごとにディレクトリを分け、`README.md` を入口にする。
- 日本語で書く。初心者も読む前提で基礎から導入し、発展として制御理論も入れる(what-is-BT と同じ)。
- root の `README.md` に、**AI が生成したこと**と**最終更新日**を書く。内容を変えたら日付を更新し、別のモデルが更新したらモデル名も直す。
- 目次の表では、ページ名を必ずリンクにする。

## 対象の版

| ソフトウェア | 版 | 確かめ方 |
|---|---|---|
| SOEM | 2.0.1 | ソースと、仮想スレーブでの実行。手元の CMake が 3.22 だったので、必要な版を下げた**コピー**でビルドした |
| IgH EtherCAT Master | 1.6.14(`4e69dfea`) | ソースを読む。サンプルはコンパイルだけ |
| ethercat_driver_ros2 | 2.0.0(`fb029896`) | **ソースを読むだけ。未ビルド、未実行** |

実機では何も確かめていない。

## 構成

| 場所 | 内容 |
|---|---|
| `docs/basics/` | 前提知識、考え方(**6 つの層**)、理論 |
| `docs/{protocol,state,data,dc,cia402}/` | 仕組み |
| `docs/master/` | IgH、SOEM、`ethercat` コマンド、リアルタイム、ROS 2 |
| `docs/debug/` | **中心の章**。症状別の手順、実験、練習問題 |
| `docs/reference/` | 逆引き、番号の表、用語集、文書と実装の違い、ライセンス |
| `docs/images/` | `tools/make_figures.py` が作る PNG |
| `examples/python/` | `ecat.py`(フレーム)、`ecat_sim.py`(仮想スレーブ)、`labs.py`、`quiz.py`、`ecat_decode.py`、`run_virtual.sh` |
| `examples/{soem,igh,ros2}/` | 診断プログラム、周期のサンプル、YAML の例 |
| `tools/check_docs.py` | 点検ツール |

## ページの形

仕組みのページは、要約 → `## イメージ` → 表 → 動作 → `## 実際の動き` → 引用 → `## 注意点` → `## 発展` の順。当てはまらない見出しは省く。

デバッグのページは、考え方 → 手順(**次の一手が決まる表**)→ 原因と対策 → 注意点。

## 文章の決まり

- です・ます調。短い文で書き、専門用語は最初に説明するかリンクする。
- 状態名は `INIT` `PREOP` `SAFEOP` `OP`。マスター / スレーブと書く(MainDevice / SubDevice への改名は `docs/basics/README.md` に記載)。
- **「戻らない」(タイムアウト)と「WKC = 0」を混同しない。** 別の故障。
- 太字の `**` を全角の括弧の隣で閉じると崩れる。良い例: `**冪等性**(べきとうせい)と`。
- 数式は `$...$` の両側に半角の空白を入れる。別行立ては ` ```math `。
- 引用は次の形を崩さない(点検ツールが照合する)。GitLab の URL は `#L10-20`。

  ```text
  出典: [`パス` L10–L20](https://github.com/OpenEtherCATsociety/SOEM/blob/v2.0.1/パス#L10-L20)
  ```

- 実験の出力は、直前に `<!-- labs 3 -->` か `<!-- quiz 3 -->` を置く。手で直さず、プログラムの出力を貼る。

## 正確さの決まり

- **文書より、ソースを優先する。** 食い違いは `docs/reference/doc-vs-implementation.md` に記録する。
- 「実行して確かめた」「ソースを読んだだけ」「推測」を書き分ける。数値の例が説明用なら、そう書く。
- 実行結果の数値を、記憶で書かない。必ず保存した出力から写す。
- 仮想スレーブの動きを、本物の仕様の根拠にしない。
- 安全の仕組み(ウォッチドッグ、偏差の制限)を切ることを、対策として勧めない。

### 間違えやすい点(確認済み)

- SOEM は `ecx_config_init()` でエラーカウンターを消す。
- `0x002D` No Sync Error は「合図が来ない」の意味。
- IgH の SYNC0 の位相は、最初に渡した `application_time` が起点。`sync1_shift` は無視される。
- IgH は時計が 5 秒で合わなくても、警告を出して先に進む。
- ethercat_driver_ros2 の起動は、全台がそろうまで無限に待つ。
- IgH の位置は 0 から、SOEM の番号は 1 から。
- Ethernet の壊れたフレームは NIC が捨てるので、キャプチャーに写らない。

## 更新の手順

1. 公式リポジトリの新しい版を、このリポジトリの外に取得する。
2. 引用を照合し、違いが出たページは**本文も**見直す。
3. 版の表記を直す(root の `README.md`、引用の URL、`docs/master/`、`docs/reference/igh-messages.md`、このファイル)。
4. ページを足したら、分類の `README.md`、root の目次、`troubleshooting.md` にも足す。
5. root の `README.md` の最終更新日を直し、下の点検を行う。

### 点検

```bash
python3 tools/check_docs.py --run                                  # リンク、画像、太字、実験の出力
python3 tools/check_docs.py --soem <DIR> --igh <DIR> --icube <DIR> # 引用
python3 tools/make_figures.py                                      # 図を作り直す(matplotlib と日本語フォント)
```

`ecat_sim.py` を変えたら、本物の SOEM からも確かめる。

```bash
cd examples/python
./run_virtual.sh <SOEM のビルド先>/samples/slaveinfo/slaveinfo veth0 -map
./run_virtual.sh <ecat_diag> veth0 3        # WKC 6、全台 0x08 になる
```

図の色は、青 `#257de0` とオレンジ `#f47230`、背景は白。シミュレーションの図は、本文にそう書く。

## Git

- コミットと push は、依頼されたときだけ行う。`main` に直接コミットせず、ブランチを作る。
- 個人情報、ホームディレクトリのパス、通信の記録 (`*.pcap`)、一時ファイルを入れない。
- `docs/reference/licenses/` の文書を消さない。
- `.github/` は what-is-BT と同じ内容。`check` のワークフローは、まだ何も点検しない仮のもの。

## 残っている課題

- 実機での確認。特に、エラーカウンターの出方、ウォッチドッグで落ちたときの WKC、DC のずらす時間。
- ethercat_driver_ros2 をビルドして、`docs/master/ros2.md` の推測(時刻の渡し方、起動ごとの位相)を確かめる。
- IgH のサンプルを実機で動かす。
- `.github/workflows/check.yml` で `tools/check_docs.py --run` を動かす。
