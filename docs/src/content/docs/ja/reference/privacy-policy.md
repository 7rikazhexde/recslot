---
title: プライバシーポリシー
---

最終更新日：2026 年 12 月 24 日

## recslot 本体

recslot は、録画した動画を PC の外に送りません。
アクセス解析もありません。
インターネットに接続するのは、次の場合だけです。

<div class="dark:sl-hidden">

![PC の中には、外に送らない録画した動画、録画とクロップとリサイズ、設定とログがある。外部には、更新の確認と GUI の部品の取得で接続する GitHub と、設定した場合だけ通知と /status で接続する Discord がある。](../../../../assets/diagrams/connections-ja-light.svg)

</div>

<div class="light:sl-hidden">

![PC の中には、外に送らない録画した動画、録画とクロップとリサイズ、設定とログがある。外部には、更新の確認と GUI の部品の取得で接続する GitHub と、設定した場合だけ通知と /status で接続する Discord がある。](../../../../assets/diagrams/connections-ja-dark.svg)

</div>

| | 接続するとき | 送る内容 |
| --- | --- | --- |
| GitHub | GUI を開いたとき（[更新の確認](/recslot/ja/gui/overview/#更新の確認)） | 最新のリリースのページへの要求。利用者や録画の情報は含まない |
| GitHub | uv か pip で入れた GUI を初めて開いたとき。Windows のインストーラーには部品が入っているため、接続しない | 画面を表示する [Flet](https://flet.dev) のプログラムへの要求 |
| Discord | [通知](/recslot/ja/settings/notifications/)を設定した場合だけ | 自分の Webhook への通知。動画のファイル名を含む |
| Discord | [/status](/recslot/ja/settings/discord-status/) を設定した場合だけ、GUI を開いている間 | 自分の bot としての接続と、`/status` への返事。ファイル名は含まない |

- **CLI**：通知を設定しなければ、どこにも接続しない
- **Webhook URL と bot のトークン**：Discord への接続だけに使う
- **IP アドレス**：一般の通信と同じく、接続先の GitHub と Discord に伝わる
- **ほかのソフト**：NVIDIA App などが送る内容は、それぞれのソフトによる
- **確認の方法**：recslot のコードのほかの部分が通信を始めると、[テスト](https://github.com/7rikazhexde/recslot/blob/main/tests/test_connections.py)が失敗する。ソースコードも公開している

## このサイト

このサイトは、バナーで「同意する」を押した場合だけ、Google アナリティクス 4 で、どのページが読まれたかを集計します。

- **目的**：ドキュメントの改善
- **収集する情報**：開いたページ、スクロール、外部サイトへのリンクのクリック、端末とブラウザーの種類、おおよその地域
- **送信先**：Google（[Google によるデータの使用](https://policies.google.com/technologies/partner-sites?hl=ja)を参照）
- **Cookie**：同意したあとの `_ga` と `_ga_*`、選択を記憶する `recslot_consent`
- **広告**：使わない

「拒否する」を押した場合は、Google に何も送りません。
選択を変えるには、各ページの一番下の「Cookie の設定」を押します。
拒否に変えると、Google アナリティクスの Cookie を削除します。

## 問い合わせ先

このポリシーについての質問は、次のどちらかで受け付けています。

- **GitHub**：[Issues](https://github.com/7rikazhexde/recslot/issues)
- **X**：[7z(7rikaz) / @tw_7rikazhexde](https://x.com/tw_7rikazhexde)

Issues と X の投稿は誰でも読めるので、個人情報、Webhook URL、bot のトークンは書かないでください。
