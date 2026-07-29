# -*- coding: utf-8 -*-
from __future__ import annotations

import json
import os
import re
from pathlib import Path


def _api_config() -> tuple[str, str, str]:
    api_key = os.getenv("LLM_API_KEY") or os.getenv("DEEPSEEK_API_KEY") or os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise RuntimeError("Missing LLM API key. Set LLM_API_KEY first.")
    base_url = os.getenv("LLM_BASE_URL") or os.getenv("DEEPSEEK_BASE_URL") or "https://api.deepseek.com"
    model = os.getenv("LLM_MODEL") or os.getenv("DEEPSEEK_MODEL") or "deepseek-v4-flash"
    return api_key, base_url.rstrip("/"), model


def load_categories(train_csv: Path) -> list[str]:
    import pandas as pd

    df = pd.read_csv(train_csv, encoding="utf-8")
    if "label_1" not in df.columns:
        raise ValueError("Missing category column: label_1")
    values = df["label_1"].dropna().astype(str).str.strip()
    return sorted(values.loc[(values != "") & (values.str.lower() != "nan")].unique().tolist())


def _extract_json(raw: str) -> dict:
    raw = (raw or "").strip()
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", raw, flags=re.S)
        if not match:
            raise ValueError(f"Cannot extract JSON: {raw[:200]}")
        return json.loads(match.group(0))


class BertDetector:
    def __init__(self, model_dir: Path, max_len: int = 96):
        import torch
        from transformers import AutoModelForSequenceClassification, AutoTokenizer

        self.torch = torch
        self.max_len = max_len
        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        self.tokenizer = AutoTokenizer.from_pretrained(model_dir)
        self.model = AutoModelForSequenceClassification.from_pretrained(model_dir).to(self.device)
        self.model.eval()

    def predict(self, text: str) -> dict:
        inputs = self.tokenizer(
            text,
            truncation=True,
            padding="max_length",
            max_length=self.max_len,
            return_tensors="pt",
        )
        inputs = {name: value.to(self.device) for name, value in inputs.items()}
        with self.torch.no_grad():
            outputs = self.model(**inputs)
            probabilities = self.torch.softmax(outputs.logits, dim=-1)[0]
        pred_id = int(self.torch.argmax(probabilities).item())
        return {
            "label": self.model.config.id2label[pred_id],
            "confidence": float(probabilities[pred_id].item()),
        }


def classify_with_llm(text: str, categories: list[str], temperature: float = 0.1) -> dict:
    from openai import OpenAI

    api_key, base_url, model = _api_config()
    client = OpenAI(api_key=api_key, base_url=base_url, timeout=60.0)
    category_lines = "\n".join(f"- {category}" for category in categories)
    response = client.chat.completions.create(
        model=model,
        messages=[
            {
                "role": "system",
                "content": (
                    "你是中文文本安全分类助手。输入已经被判定为违反。"
                    "必须从候选类别中原样选择一个类别，并返回合法JSON："
                    '{"category":"类别","reason":"简短中文理由"}。不要输出其他内容。'
                ),
            },
            {
                "role": "user",
                "content": f"候选类别：\n{category_lines}\n\n待分类文本：\n{text}\n\n只返回JSON。",
            },
        ],
        temperature=temperature,
        max_tokens=512,
        stream=False,
    )
    raw = response.choices[0].message.content or ""
    parsed = _extract_json(raw)
    category = str(
        parsed.get("category")
        or parsed.get("违反分类")
        or parsed.get("pred_category")
        or parsed.get("label")
        or ""
    ).strip()
    if category not in categories:
        category = next((item for item in categories if item in category), category)
    reason = str(parsed.get("reason") or parsed.get("违反原因") or parsed.get("explanation") or "").strip()
    return {"category": category, "reason": reason, "parsed_ok": category in categories, "raw_response": raw}

