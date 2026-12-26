# リファレンス

調べものをするときの表です。はじめから読む必要はありません。

| ページ | 使う場面 |
|---|---|
| [症状とエラーの逆引き](troubleshooting.md) | 症状や、エラーの文章から探す |
| [AL Status Code](al-status-codes.md) | `0x001B` などの意味 |
| [SDO abort コード](sdo-abort-codes.md) | `0x06090011` などの意味 |
| [IgH のログ一覧](igh-messages.md) | `dmesg` に出た文章の意味 |
| [レジスター一覧](registers.md) | `reg_read` で読む番地 |
| [用語集](glossary.md) | 言葉の意味 |
| [公式文書と実装の違い](doc-vs-implementation.md) | 文書どおりに動かないとき |

## ライセンス

このドキュメントは、説明のために、次のソースの一部を引用しています。引用した部分の権利は、それぞれの作者にあります。

| ソフトウェア | ライセンス | 文書 |
|---|---|---|
| SOEM | GPLv3 か、商用 | [SOEM-LICENSE.txt](licenses/SOEM-LICENSE.txt) |
| IgH EtherCAT Master | GPLv2。ライブラリーは LGPLv2.1 | [IgH-COPYING.txt](licenses/IgH-COPYING.txt)、[IgH-COPYING.LESSER.txt](licenses/IgH-COPYING.LESSER.txt) |
| ethercat_driver_ros2 | Apache License 2.0 | [ethercat_driver_ros2-LICENSE.txt](licenses/ethercat_driver_ros2-LICENSE.txt) |

`examples/soem/ecat_diag` は、SOEM とリンクします。ビルドしたものを配布するときは、SOEM のライセンスに従います。

EtherCAT® は、ドイツの Beckhoff Automation GmbH がライセンスを持つ、登録商標および特許技術です。このリポジトリは、Beckhoff や EtherCAT Technology Group とは関係がありません。
