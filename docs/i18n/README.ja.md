# Agtoosa

> 本書は[英語版 README](../../README.md) の要約翻訳です。英語版が正本です。

### AI がコードを書く。Agtoosa は、AI がまずあなたのプロジェクトを理解していることを確かめます。

Agtoosa は AI コーディングアシスタントに**プロジェクトの地図**と、シンプルな**計画・構築・リリース**の流れを提供します。あなたのコンピューター上で動作し、コードをどこにも送信しません。

## インストール

Python 3.11 以降と Git が必要です。

```bash
cd path/to/your-project
curl -fsSL https://raw.githubusercontent.com/sky2464/Agtoosa/main/install.sh | bash -s -- --onboard
```

その後、AI アシスタントでフォルダーを開き `/ag` と入力すると、次の手順を教えてくれます。

## 6 つのコマンド

| コマンド | 内容 |
|---|---|
| `agtoosa onboard` | このリポジトリをセットアップする |
| `agtoosa spec` | 作りたいものを書き出す |
| `agtoosa next` | 次の一手を実行する |
| `agtoosa query "..."` | コードについて質問する |
| `agtoosa status` | プロジェクトの現状を見る |
| `agtoosa ship` | 完了した作業を確認してリリースする |

## リンク

[ビジョンと価値観](../../VISION_VALUES.md) · [行動規範](../../CODE_OF_CONDUCT.md) · [サポート](../../SUPPORT.md) · [セキュリティ](../../SECURITY.md) · [リリース](../../RELEASING.md) · [ベンチマーク](../../BENCHMARKS.md)
