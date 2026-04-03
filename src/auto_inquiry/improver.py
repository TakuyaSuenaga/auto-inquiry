"""プロンプト自己改善モジュール

仕組み:
1. 承認済みで編集されたケースを収集（AI草案 vs スタッフ最終版）
2. Claudeに差分パターンを分析させる
3. 改善されたSYSTEM_PROMPTを生成させる
4. 新バージョンをDBに保存してアクティブ化
"""
import os

import anthropic
from dotenv import load_dotenv

from . import storage
from .prompts import SYSTEM_PROMPT as DEFAULT_SYSTEM_PROMPT

# server.py から参照できるように再エクスポート
SYSTEM_PROMPT = DEFAULT_SYSTEM_PROMPT

load_dotenv()

MODEL = "claude-sonnet-4-6"  # 分析はSonnetを使用
MIN_SAMPLES = 3  # 改善に必要な最低サンプル数

ANALYSIS_PROMPT = """あなたはカスタマーサポートのプロンプトエンジニアです。

以下は、AIが生成した回答草案をスタッフが編集した事例です。
各事例には「AI草案」と「スタッフが修正した最終版」が含まれています。

{cases}

## タスク
上記の編集パターンから、以下を分析してください：
1. AIの草案にどのような問題が繰り返し見られるか（3点以内で簡潔に）
2. 現在のシステムプロンプトをどう改善すべきか（具体的な追記・変更内容）

## 現在のシステムプロンプト
{current_prompt}

## 出力形式（このフォーマット厳守）
### 問題点
- （問題1）
- （問題2）

### 改善後のシステムプロンプト（全文）
（改善されたプロンプトの全文をここに書く）

### 改善理由（1〜2文）
（なぜこの変更を加えたか）
"""


def analyze_and_improve() -> dict:
    """
    編集履歴を分析してプロンプトを改善する。

    Returns:
        {
            "status": "improved" | "skipped",
            "reason": str,
            "issues": str,          # 検出された問題点
            "new_prompt": str,      # 改善後のプロンプト
            "improvement_reason": str,
            "version_id": int | None,
        }
    """
    cases = storage.get_approved_with_edits(limit=20)

    if len(cases) < MIN_SAMPLES:
        return {
            "status": "skipped",
            "reason": f"サンプル不足（{len(cases)}/{MIN_SAMPLES}件）。承認済みの編集ケースが{MIN_SAMPLES}件以上必要です。",
            "issues": None,
            "new_prompt": None,
            "improvement_reason": None,
            "version_id": None,
        }

    # 現在のアクティブプロンプト（なければデフォルト）
    active = storage.get_active_prompt()
    current_prompt = active["content"] if active else DEFAULT_SYSTEM_PROMPT

    # 事例をテキストに整形
    cases_text = ""
    for i, case in enumerate(cases, 1):
        cases_text += f"""
--- 事例 {i} （カテゴリ: {case['category']}）---
【問い合わせ】
件名: {case['subject']}
本文: {case['body']}

【AI草案】
{case['draft']}

【スタッフ修正版】
{case['final_response']}
"""

    prompt = ANALYSIS_PROMPT.format(
        cases=cases_text,
        current_prompt=current_prompt,
    )

    client = anthropic.Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))
    message = client.messages.create(
        model=MODEL,
        max_tokens=2000,
        messages=[{"role": "user", "content": prompt}],
    )
    raw = message.content[0].text.strip()

    # パース
    issues = _extract_section(raw, "### 問題点", "### 改善後のシステムプロンプト")
    new_prompt = _extract_section(raw, "### 改善後のシステムプロンプト（全文）", "### 改善理由")
    improvement_reason = _extract_section(raw, "### 改善理由（1〜2文）", None)

    if not new_prompt:
        return {
            "status": "skipped",
            "reason": "プロンプトの抽出に失敗しました。",
            "issues": issues,
            "new_prompt": None,
            "improvement_reason": improvement_reason,
            "version_id": None,
        }

    version_id = storage.save_prompt_version(new_prompt.strip(), improvement_reason.strip())

    return {
        "status": "improved",
        "reason": f"{len(cases)}件の編集事例を分析してプロンプトを改善しました。",
        "issues": issues.strip() if issues else "",
        "new_prompt": new_prompt.strip(),
        "improvement_reason": improvement_reason.strip() if improvement_reason else "",
        "version_id": version_id,
    }


def _extract_section(text: str, start_marker: str, end_marker: str | None) -> str:
    """マーカー間のテキストを抽出する"""
    start = text.find(start_marker)
    if start == -1:
        return ""
    start += len(start_marker)
    if end_marker:
        end = text.find(end_marker, start)
        return text[start:end].strip() if end != -1 else text[start:].strip()
    return text[start:].strip()


def get_current_system_prompt() -> str:
    """現在アクティブなシステムプロンプトを返す（なければデフォルト）"""
    active = storage.get_active_prompt()
    return active["content"] if active else DEFAULT_SYSTEM_PROMPT
