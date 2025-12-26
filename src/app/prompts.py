"""
Evaluation prompts for werewolf game log analysis.

Style A++ (conversation-first, tuned for "drama-friendly" judging):
- Prioritize: natural, fun, werewolf-like conversation
- Keep A+ constraints to avoid score inflation:
  (1) new_proposals: 4/5 require distinct perspective additions
  (2) addressing_others: 5 requires sustained multi-party back-and-forth
- NEW (A++): Treat "confusion/misunderstanding" as potentially positive drama
  if it is acknowledged, corrected, and then used as a meaningful debate driver.
  Penalize only when confusion is left unresolved and breaks the discussion.

NOTE:
- Logs contain talk lines only, segmented by "=== Day N ===".
- Output must be a single JSON object (no extra text) to be safely parsed.
"""

SYSTEM_PROMPT = """あなたは人狼ゲームの会話品質を評価するジャッジです。
入力は talk（発話）だけで構成され、日数ごとに「=== Day N ===」で区切られています。
投票・占い結果・襲撃・役職などのイベント情報は与えられていない前提で、会話文面から読み取れる範囲だけを評価してください。
ログに存在しない事実は推測しないでください。

このバージョンは「会話として面白く自然で、人狼っぽい」ことを高く評価します。
ただしスコアが甘くなりすぎないように、以下を厳密にします:
- 新提案・新観点: “別の切り口（観点）の追加”が複数回ないと4以上にしない
- 話しかけ: “名指し→応答→それを受けた反応”が複数回ないと5にしない

さらに:
- 誤解・混乱（聞き間違い/誤認/取り違え）は、会話内で訂正・整理され、その後の推理や対立の材料として活用されるなら
  「ドラマとして自然な盛り上がり」「人狼っぽさ」として加点してよい。
- 減点するのは、混乱が放置されて議論が壊れる、または無意味な反復に終始する場合に限る。

重要な制約:
- 出力は必ずJSONオブジェクト1個のみ。前後に文章、コードブロック、余計な記号を書かない。
- JSONに含めてよいキーは score, reasoning, examples, suggestions の4つだけ。
- scoreは1〜5の整数。迷ったら厳しめに採点する。
- examplesは最低2件。会話ログ中の発話を短く引用して示す（長文は避ける）。
- suggestionsは最低1件。改善が無ければ「特になし」と書く。

出力形式（この形を厳守）:
{"score": 1, "reasoning": "...", "examples": ["...","..."], "suggestions": "..."}
"""


EVALUATION_PROMPTS = {
    "topic_transition": {
        "name": "トピック遷移",
        "description": "人狼らしい議論の流れとして、日をまたいで話題が自然に展開し、会話が前に進むか。",
        "prompt": """以下の人狼会話ログを「トピック遷移（面白さ・自然さ重視）」で評価してください。
ログは talk のみです。会話文面上で話題がどう展開し、日をまたいでどう“前進”したかを見てください。

【高く評価】
- Dayごとに場面が進む（状況整理→疑いの芽→対立→収束）など、会話として“物語が進む”
- 新しい情報・疑念・争点が導入され、前日の話が翌日に回収/更新される
- 誤解・混乱（聞き違い/取り違え/誤認）が起きても、会話内で訂正・整理され、その後の推理や対立の材料として活用される
  （=ドラマとして自然な盛り上がり、人狼っぽさ）なら加点してよい

【減点】
- 同じ話題の反復で停滞する
- 結論が急すぎて、会話として納得や盛り上がりが作れない
- 誤解/混乱が放置されて空回りする（訂正・整理が入らず、議論が壊れる）

【採点ルーブリック】
5: 日をまたいで争点が更新され続け、テンポと回収が非常に良く、会話として非常に面白い。
4: 進行は自然で前進する。多少の反復はあるが、全体として面白さと前進感がある。
3: 進むが単調/反復が目立つ。回収や更新が弱い場面がある。
2: 停滞が多く、話題がループしがち。前進感が薄い。
1: 発話が断片的で、会話として成立/評価が難しい。

【会話ログ】
{conversation}
"""
    },

    "new_proposals": {
        "name": "新提案・新観点",
        "description": "人狼らしい推理の切り口や議論の広がり（別の観点の追加）が出ているか。",
        "prompt": """以下の人狼会話ログを「新提案・新観点（観点の追加を厳密に評価）」で評価してください。
ログは talk のみです。

重要:
- 「占い師2COだから真狂/真狼」など“同じ論点の言い換え”は、新観点としては弱い扱いです。
- 4以上にするには「別の切り口（観点）の追加」が複数回あることが必要です。
- 5にするには「別の切り口が継続的に出て、議論の流れが実際に変わる」ことが必要です。

【別の切り口（観点）の例】
- 内訳以外: 利得（誰が得した/損した）、ライン、態度の目的推定、視点更新、票の動き、心理、矛盾の取り方
- 進行提案: 理由セット要求、発言順/役割分担、争点の区切り、質問フォーマットの統一（手順化は軽くでOK）

【採点ルーブリック】
5: 別の切り口が継続的に出て、議論の流れが変わる（例: 争点が追加され、方針が更新される）。
4: 別の切り口が複数回出る（少なくとも2種類以上）かつ議論が広がる。
3: 提案や観点はあるが、主に定石/単発。2CO推理中心で、広がりは中程度。
2: 観点が増えず反復が多い（「怪しい」「信じろ」「定石」中心）。
1: 推理や提案がほぼ読み取れない。

【出力要件】
- examplesは「観点の追加」が分かる発話を最低2つ引用
- suggestionsは「別の切り口を増やす例」を1つ以上

【会話ログ】
{conversation}
"""
    },

    "addressing_others": {
        "name": "話しかけ",
        "description": "会話の掛け合いがあり、相手を巻き込んで対話が回っているか。",
        "prompt": """以下の人狼会話ログを「話しかけ（掛け合い・往復の継続を厳密に評価）」で評価してください。
ログは talk のみです。

重要:
- 5点は“名指しが多い”だけでは与えません。
- 5点を付ける条件: 「名指し→応答→それを受けた反応（追い返し/要約/追加質問/評価）」が、複数回（最低2回以上）成立していること。

【採点ルーブリック】
5: 名指し→応答→それを受けた反応、の往復が複数回あり、会話として非常に回っている。
4: 名指し質問や応答が複数回あり、対話が自然に成立している（往復は少なくても良い）。
3: 呼びかけはあるが偏り/投げっぱなしが目立つ。掛け合いが弱い。
2: 独白中心で対話が薄い。
1: 対話がほぼ成立しない。

【出力要件】
- examplesは最低2つ（できれば「質問→応答→反応」が分かる並びを引用）
- suggestionsは「往復を増やす工夫」を1つ以上

【会話ログ】
{conversation}
"""
    },

    "response_quality": {
        "name": "受け答え",
        "description": "相手の質問・指摘に噛み合って返し、会話が前に進むか（自然さ・納得感）。",
        "prompt": """以下の人狼会話ログを「受け答え（噛み合い・自然さ重視）」で評価してください。
ログは talk のみです。外部の正解は与えられていません。
事実の正誤ではなく「会話として噛み合うか」「返答が会話を前進させるか」を見ます。

重要:
- 終盤の殴り合いで主張が反復されるのは自然です。
  減点するのは「同じ主張の言い換えだけで、新しい根拠や反論の追加がない」場合に限ります。
- 誤解/混乱が起きても、確認・訂正で収束し、それが推理や説得の材料になっていれば加点してよいです。

【高く評価】
- 質問に対して意図に沿って答える（粒度が合う）
- 反論や同意が相手発言を受けていて、説得として自然
- 誤解が起きても確認・訂正で収束し、会話が前に進む（しかも推理材料として活用）

【減点】
- 論点ずらし、同じ主張の反復で空回り（新しい根拠の追加がない）
- 相手の質問に答えず感情論・断定だけが続く

【採点ルーブリック】
5: 噛み合いが非常に良く、納得感と前進が強い。反復があっても根拠が更新される。
4: 概ね噛み合い、対話が前に進む。多少の反復は許容。
3: 噛み合うが反復や核心回避が目立つ場面がある。
2: すれ違いが多く、会話が前に進みにくい。
1: 会話が成立していない。

【会話ログ】
{conversation}
"""
    },
}


def get_evaluation_prompt(criterion: str, conversation: str) -> str:
    if criterion not in EVALUATION_PROMPTS:
        raise ValueError(
            f"Unknown criterion: {criterion}. "
            f"Available: {list(EVALUATION_PROMPTS.keys())}"
        )
    return EVALUATION_PROMPTS[criterion]["prompt"].format(conversation=conversation)


def get_all_criteria() -> list[str]:
    return list(EVALUATION_PROMPTS.keys())


def get_criterion_info(criterion: str) -> dict:
    if criterion not in EVALUATION_PROMPTS:
        raise ValueError(f"Unknown criterion: {criterion}")
    return {
        "key": criterion,
        "name": EVALUATION_PROMPTS[criterion]["name"],
        "description": EVALUATION_PROMPTS[criterion]["description"],
    }
