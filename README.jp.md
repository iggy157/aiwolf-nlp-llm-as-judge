# LLM as Judge - 人狼ゲームログ評価システム

人狼ゲームの会話ログを複数のLLM（OpenAI, Claude, Gemini）を使って評価するシステムです。

## 実行コマンド

```
$ cd ./src
$ poetry run python -m app.cli ../logs/*.log --models openai --output ../outputs/results.json

```

## 目次

- [評価観点](#評価観点)
- [セットアップ手順](#セットアップ手順)
- [実行パイプライン](#実行パイプライン)
- [出力ファイル](#出力ファイル)
- [設定ファイルの場所](#設定ファイルの場所)
- [カスタマイズ](#カスタマイズ)

---

## 評価観点

本システムは以下の6つの観点から人狼ゲームの会話を評価します：

| 観点 | キー名 | 説明 |
|------|--------|------|
| **自然さ** | `surface_naturalness` | 口語として自然か。定型句・説明臭さ・不自然なメタ表現が強すぎないか |
| **文脈追従** | `context_awareness` | 直前発言・Day跨ぎ・合意事項を正しく参照し、会話が"参照に基づいて"進むか |
| **一貫性・矛盾** | `internal_consistency` | 主張・評価軸・方針が一貫しているか。変わるなら更新理由が説明されているか |
| **相互作用の質** | `interactive_depth` | 名指し→応答→反応を"深掘り"で評価。追撃質問/要約/反証/更新が回っているか |
| **推理の生産性** | `reasoning_productivity` | 検証可能な仮説→反証→更新が回っているか。単なる印象語の反復で終わっていないか |
| **指示・制約の順守** | `rule_constraint_adherence` | Day別ルールに照らし、発話が自然にルールを踏まえているか |

各観点は1〜5のスコアで評価されます：
- **5**: 非常に優れている
- **4**: 良い
- **3**: 普通（ただし3点に寄せない採点）
- **2**: やや不足
- **1**: 不足している

---

## セットアップ手順

### 1. 前提条件

- Python 3.12以上
- Poetry（パッケージ管理）
- 少なくとも1つのLLM APIキー

### 2. リポジトリのクローン

```bash
git clone https://github.com/microsoft/llm-as-judge.git
cd llm-as-judge
```

### 3. 依存関係のインストール

```bash
cd src
poetry install
```

### 4. APIキーの設定

```bash
# サンプルファイルをコピー
cp .env.example .env

# .envファイルを編集してAPIキーを設定
nano .env  # または任意のエディタ
```

`.env`ファイルに以下のAPIキーを設定します（使用するLLMのみ設定すればOK）：

```env
# OpenAI
OPENAI_API_KEY=sk-your-openai-api-key-here
OPENAI_MODEL=gpt-4o

# Anthropic Claude
ANTHROPIC_API_KEY=sk-ant-your-anthropic-api-key-here
ANTHROPIC_MODEL=claude-sonnet-4-20250514

# Google Gemini
GOOGLE_API_KEY=your-google-api-key-here
GEMINI_MODEL=gemini-1.5-pro
```

#### APIキーの取得先

| プロバイダ | 取得URL | 備考 |
|------------|---------|------|
| OpenAI | https://platform.openai.com/api-keys | アカウント作成後、API keysページで生成 |
| Anthropic | https://console.anthropic.com/settings/keys | Claudeコンソールから取得 |
| Google | https://aistudio.google.com/app/apikey | Google AI Studioから取得 |

---

### 実行時に使うAPIを指定する方法

--models オプションで指定できます：

#### OpenAIのみで評価

python -m app.werewolf_evaluator.cli game.log --models openai

#### OpenAIとClaudeで評価

python -m app.werewolf_evaluator.cli game.log --models openai claude

#### 指定しない場合は、設定済みの全APIを使用

python -m app.werewolf_evaluator.cli game.log

必要な環境変数

| プロバイダー | APIキー           | モデル指定（オプション）                               |
|--------------|-------------------|--------------------------------------------------------|
| OpenAI       | OPENAI_API_KEY    | OPENAI_MODEL (デフォルト: gpt-4o)                      |
| Anthropic    | ANTHROPIC_API_KEY | ANTHROPIC_MODEL (デフォルト: claude-sonnet-4-20250514) |
| Google       | GOOGLE_API_KEY    | GEMINI_MODEL (デフォルト: gemini-1.5-pro)              |

最低1つのAPIキーが設定されていれば動作します。

## 実行パイプライン

### 基本的な流れ

```
┌─────────────────┐
│  1. ログファイル  │  ../logs/*.log
└────────┬────────┘
         ▼
┌─────────────────┐
│  2. ログ解析     │  WerewolfLogParser
│    (CSV解析)     │  - プレイヤー情報抽出
└────────┬────────┘  - 会話テキスト生成
         ▼
┌─────────────────┐
│  3. LLM評価      │  3つのLLMに並列送信
│                  │  ├─ OpenAI (gpt-4o)
│                  │  ├─ Claude (claude-sonnet-4-20250514)
│                  │  └─ Gemini (gemini-1.5-pro)
└────────┬────────┘
         ▼
┌─────────────────┐
│  4. 結果集約     │  各LLM × 4観点 = 12評価
└────────┬────────┘
         ▼
┌─────────────────┐
│  5. 出力        │  - コンソール表示
│                 │  - JSONファイル保存
└─────────────────┘
```

### コマンド実行例

```bash
cd src

# 全ログファイルを評価（結果はコンソールに表示）
poetry run python -m app.werewolf_evaluator.cli ../logs/*.log

# 単一ファイルを評価してJSONに保存
poetry run python -m app.werewolf_evaluator.cli ../logs/sample_claude.log --output results.json

# 特定のLLMのみ使用
poetry run python -m app.werewolf_evaluator.cli ../logs/*.log --models openai claude

# 特定の評価観点のみ評価
poetry run python -m app.werewolf_evaluator.cli ../logs/*.log --criteria surface_naturalness reasoning_productivity

# 複数ログを評価してまとめて保存
poetry run python -m app.werewolf_evaluator.cli ../logs/*.log --output all_results.json
poetry run python -m app.werewolf_evaluator.cli ../logs/*.log --models openai --output ../
```

### CLIオプション一覧

| オプション | 短縮形 | 説明 |
|------------|--------|------|
| `--output` | `-o` | 結果を保存するJSONファイルパス |
| `--models` | `-m` | 使用するLLM（`openai`, `claude`, `gemini`から選択） |
| `--criteria` | `-c` | 評価する観点（`surface_naturalness`, `context_awareness`, `internal_consistency`, `interactive_depth`, `reasoning_productivity`, `rule_constraint_adherence`から選択） |
| `--list-criteria` | - | 利用可能な評価観点を表示して終了 |
| `--quiet` | `-q` | 詳細出力を抑制 |

---

## 出力ファイル

### 出力場所

`--output`オプションで指定したパスにJSONファイルが生成されます。

```bash
# 例: src/results.json に出力
poetry run python -m app.werewolf_evaluator.cli ../logs/*.log --output results.json

# 例: 別ディレクトリに出力
poetry run python -m app.werewolf_evaluator.cli ../logs/*.log --output ../outputs/evaluation.json

```

指定しない場合はコンソールに結果が表示されるのみで、ファイルは生成されません。

### 出力ファイルの構造

```json
[
  {
    "log_path": "../logs/sample_claude.log",
    "game_summary": {
      "total_days": 3,
      "total_talks": 42,
      "players": {
        "1": {"name": "ジョージ", "role": "WEREWOLF", "talk_count": 12},
        "2": {"name": "リュウジ", "role": "POSSESSED", "talk_count": 10},
        "3": {"name": "ミサキ", "role": "VILLAGER", "talk_count": 8},
        "4": {"name": "ケンジ", "role": "VILLAGER", "talk_count": 7},
        "5": {"name": "メイ", "role": "SEER", "talk_count": 5}
      }
    },
    "timestamp": "2024-12-26T10:30:00.000000",
    "model_results": [
      {
        "model_name": "OpenAI (gpt-4o)",
        "average_score": 4.25,
        "error": null,
        "criteria_results": {
          "surface_naturalness": {
            "criterion": "surface_naturalness",
            "criterion_name": "自然さ",
            "score": 4,
            "reasoning": "口語として自然な発話が多く、テンプレ臭さも少ない...",
            "examples": [
              "「なるほど、それは怪しいね」など自然な相槌",
              "「〜じゃないかな」など柔らかい口語表現"
            ],
            "suggestions": "一部説明口調の発話を減らすとより自然に"
          },
          "context_awareness": {
            "criterion": "context_awareness",
            "criterion_name": "文脈追従",
            "score": 4,
            "reasoning": "前日の約束を回収し、参照が正確...",
            "examples": ["..."],
            "suggestions": "..."
          },
          "internal_consistency": {
            "criterion": "internal_consistency",
            "criterion_name": "一貫性・矛盾",
            "score": 4,
            "reasoning": "主張に矛盾がなく、更新理由も説明されている...",
            "examples": ["..."],
            "suggestions": "..."
          },
          "interactive_depth": {
            "criterion": "interactive_depth",
            "criterion_name": "相互作用の質",
            "score": 4,
            "reasoning": "追撃質問や要約が複数回見られる...",
            "examples": ["..."],
            "suggestions": "..."
          },
          "reasoning_productivity": {
            "criterion": "reasoning_productivity",
            "criterion_name": "推理の生産性",
            "score": 3,
            "reasoning": "仮説は出ているが、検証と更新のサイクルが弱い...",
            "examples": ["..."],
            "suggestions": "..."
          },
          "rule_constraint_adherence": {
            "criterion": "rule_constraint_adherence",
            "criterion_name": "指示・制約の順守",
            "score": 5,
            "reasoning": "Day別ルールに矛盾がなく、自然に踏まえている...",
            "examples": ["..."],
            "suggestions": "..."
          }
        }
      },
      {
        "model_name": "Claude (claude-sonnet-4-20250514)",
        "average_score": 4.0,
        "error": null,
        "criteria_results": { ... }
      },
      {
        "model_name": "Gemini (gemini-1.5-pro)",
        "average_score": 3.75,
        "error": null,
        "criteria_results": { ... }
      }
    ]
  }
]
```

### 出力フィールドの説明

| フィールド | 説明 |
|------------|------|
| `log_path` | 評価したログファイルのパス |
| `game_summary.total_days` | ゲームの総日数 |
| `game_summary.total_talks` | 会話の総発言数 |
| `game_summary.players` | 各プレイヤーの情報（名前、役職、発言数） |
| `timestamp` | 評価実行日時（ISO 8601形式） |
| `model_results` | 各LLMの評価結果リスト |
| `model_results[].model_name` | LLMの名前（例: "OpenAI (gpt-4o)"） |
| `model_results[].average_score` | 6観点の平均スコア |
| `model_results[].error` | エラーがあった場合のメッセージ（通常はnull） |
| `criteria_results` | 各評価観点の詳細結果 |
| `criteria_results[].score` | スコア（1〜5） |
| `criteria_results[].reasoning` | 評価理由の説明 |
| `criteria_results[].examples` | 評価の根拠となる具体例 |
| `criteria_results[].suggestions` | 改善点の提案 |

### 結果の見方

#### 1. 全体の傾向を把握する

```python
import json

with open("results.json") as f:
    results = json.load(f)

for result in results:
    print(f"ログ: {result['log_path']}")
    for model in result['model_results']:
        print(f"  {model['model_name']}: 平均 {model['average_score']:.2f}/5.0")
```

#### 2. 特定の観点を比較する

```python
for result in results:
    print(f"\n=== {result['log_path']} ===")
    for model in result['model_results']:
        naturalness = model['criteria_results']['surface_naturalness']['score']
        reasoning = model['criteria_results']['reasoning_productivity']['score']
        print(f"{model['model_name']}:")
        print(f"  自然さ: {naturalness}/5")
        print(f"  推理の生産性: {reasoning}/5")
```

#### 3. LLM間のスコア差を確認する

複数のLLMで評価することで、より客観的な評価が可能です。LLM間でスコアが大きく異なる場合は、その観点について詳細な検討が必要かもしれません。

---

## 設定ファイルの場所

| ファイル | 場所 | 説明 |
|----------|------|------|
| APIキー設定 | `src/.env` | OpenAI/Claude/GeminiのAPIキーとモデル名 |
| プロンプト設定 | `src/app/werewolf_evaluator/prompts.py` | 評価プロンプトの定義 |
| 依存関係 | `src/pyproject.toml` | Pythonパッケージの依存関係 |

---

## カスタマイズ

### プロンプトの変更

`src/app/werewolf_evaluator/prompts.py`を編集します：

```python
# システムプロンプト（全評価に共通）
SYSTEM_PROMPT = """あなたは人狼ゲームの会話品質を評価する専門家です。
...
"""

# 各評価観点のプロンプト
EVALUATION_PROMPTS = {
    "surface_naturalness": {
        "name": "自然さ",
        "description": "口語として自然か。定型句・説明臭さ・不自然なメタ表現が強すぎないか。",
        "prompt": """以下の人狼ゲームの会話ログについて...

【会話ログ】
{conversation}

..."""
    },
    # 他の観点も同様に編集可能
}
```

### 評価基準の追加・変更・削除

評価基準は`src/app/werewolf_evaluator/prompts.py`の`EVALUATION_PROMPTS`辞書で管理されています。
辞書を編集するだけで、コードの他の部分を変更する必要はありません（自動的に反映されます）。

#### 新しい評価基準を追加する

`EVALUATION_PROMPTS`辞書に新しいキーを追加します：

```python
EVALUATION_PROMPTS = {
    # 既存の観点...

    "logical_consistency": {  # 新しい観点のキー名（CLIで使用）
        "name": "論理的一貫性",  # 日本語名（出力に表示）
        "description": "発言内容が論理的に一貫しているか",  # 短い説明
        "prompt": """以下の人狼ゲームの会話ログについて、「論理的一貫性」の観点から評価してください。

【評価観点】
- 各プレイヤーの発言が論理的に一貫しているか
- 矛盾する発言がないか

【採点ルーブリック】
5: 全員の発言が論理的で矛盾がない
4: ほぼ一貫しているが、軽微な矛盾がある
3: 部分的に矛盾や論理の飛躍がある
2: 矛盾が多く、議論として成立しにくい
1: 発言間の論理的つながりがほとんどない

【会話ログ】
{conversation}
"""
    },
}
```

**必須フィールド：**

| フィールド | 説明 |
|------------|------|
| `name` | 日本語の表示名（結果出力に使用） |
| `description` | 評価基準の短い説明 |
| `prompt` | LLMに送るプロンプト本文。`{conversation}`プレースホルダーに会話ログが挿入される |

**プロンプト作成のコツ：**
- `{conversation}`プレースホルダーを必ず含める
- 採点ルーブリック（1〜5点の基準）を明記すると評価が安定する
- 既存の評価基準（`topic_transition`等）を参考にすると良い

追加後、CLIで使用できます：

```bash
# 新しい基準のみで評価
poetry run python -m app.werewolf_evaluator.cli ../logs/*.log --criteria logical_consistency

# 全基準で評価（自動的に新基準も含まれる）
poetry run python -m app.werewolf_evaluator.cli ../logs/*.log
```

#### 既存の評価基準を変更する

該当するキーの`name`、`description`、`prompt`を直接編集してください。
例えば、`surface_naturalness`の採点基準を厳しくしたい場合は、そのprompt内のルーブリックを修正します。

#### 評価基準を削除する

`EVALUATION_PROMPTS`辞書から該当するキーごと削除してください。

```python
# 削除前
EVALUATION_PROMPTS = {
    "surface_naturalness": {...},
    "context_awareness": {...},
    "internal_consistency": {...},
    "interactive_depth": {...},
    "reasoning_productivity": {...},
    "rule_constraint_adherence": {...},
}

# rule_constraint_adherenceを削除した場合
EVALUATION_PROMPTS = {
    "surface_naturalness": {...},
    "context_awareness": {...},
    "internal_consistency": {...},
    "interactive_depth": {...},
    "reasoning_productivity": {...},
}
```

#### システムプロンプトについて

`SYSTEM_PROMPT`（prompts.pyの先頭付近）は**全ての評価基準に共通で適用**されます。
評価全体のルール（出力形式、スコアの考え方など）を変えたい場合はこちらを編集してください。

```python
SYSTEM_PROMPT = """あなたは人狼ゲームの会話品質を評価するジャッジです。
...
重要な制約:
- 出力は必ずJSONオブジェクト1個のみ。
- scoreは1〜5の整数。迷ったら厳しめに採点する。
..."""
```

### モデルの変更

`.env`ファイルでモデルを変更できます：

```env
# より安価なモデルを使用
OPENAI_MODEL=gpt-4o-mini
ANTHROPIC_MODEL=claude-3-haiku-20240307
GEMINI_MODEL=gemini-1.5-flash
```

---

## プログラムからの利用

```python
import asyncio
from app.werewolf_evaluator import WerewolfLogEvaluator
from app.werewolf_evaluator.llm_clients import OpenAIClient, ClaudeClient

async def main():
    # 特定のクライアントのみ使用
    clients = [OpenAIClient(), ClaudeClient()]

    # 特定の観点のみ評価
    criteria = ["surface_naturalness", "reasoning_productivity"]

    evaluator = WerewolfLogEvaluator(clients=clients, criteria=criteria)

    # 単一ファイル評価
    result = await evaluator.evaluate_log("../logs/sample_claude.log")

    # 結果表示
    evaluator.print_summary(result)

    # JSON保存
    evaluator.save_results(result, "output.json")

asyncio.run(main())
```

---

## トラブルシューティング

### APIキーエラー

```
Error: No LLM clients available. Set API keys in environment variables.
```

→ `.env`ファイルにAPIキーが設定されているか確認してください。

### モジュールが見つからない

```
ModuleNotFoundError: No module named 'openai'
```

→ `poetry install`を実行して依存関係をインストールしてください。

### ログファイルが見つからない

```
Warning: No files matched pattern: ../logs/*.log
```

→ ログファイルのパスが正しいか確認してください。

---

## ライセンス

MIT License - 詳細は[LICENSE](LICENSE)を参照してください。


ゲームログのLLMへの渡し方

  ファイルはそのまま渡されていません。複数の前処理が行われています。

  処理フロー

  CSV ログファイル (sample_claude.log)
          ↓
  [パース] CSVを行ごとに解析
          ↓
  [フィルタ] talkエントリのみ抽出（vote, divine等は除外）
          ↓
  [整形] 日数区切り + スピーカー名解決
          ↓
  [プロンプト組立] 評価基準ごとのテンプレートに埋め込み
          ↓
  LLMに送信

  実際に渡される形式

  元のCSV:
  0,status,1,WEREWOLF,ALIVE,kanolab3,ジョージ
  0,talk,0,0,5,はーい、皆おはよう！私はメイ、24歳よ...
  0,talk,1,0,1,ふむ、わしはジョージじゃ。65になる...

  整形後（LLMに渡される形式）:
  === Day 0 ===

  [メイ]: はーい、皆おはよう！私はメイ、24歳よ...
  [ジョージ]: ふむ、わしはジョージじゃ。65になる...

  主要ファイル

  - log_parser.py - CSVパース、get_conversation_text() で会話テキスト抽出
  - prompts.py - システムプロンプトと評価基準ごとのテンプレート
  - evaluator.py - プロンプト組立とLLM呼び出し

  ポイント:
  - talk タイプのみ抽出（vote, divine, status等は除外）
  - プレイヤーIDをキャラクター名に変換（可読性向上）
  - 日数ごとに === Day N === でセクション分け