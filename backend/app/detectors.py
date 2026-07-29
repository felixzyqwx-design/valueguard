from __future__ import annotations

import importlib.util
import os
from pathlib import Path
from types import ModuleType
from typing import Protocol

from app.config import Settings
from app.llm_client import DeepSeekClient
from app.models import DetectionResult


class Detector(Protocol):
    mode: str
    is_demo: bool

    def detect(self, text: str) -> DetectionResult: ...


class DemoDetector:
    """Deterministic process demo; it is never presented as a trained model."""

    mode = "demo"
    is_demo = True

    _rules: tuple[tuple[tuple[str, ...], str, str], ...] = (
        (
            ("数据泄露", "违规收集", "网络攻击", "恶意代码", "敏感数据", "网络安全"),
            "网络安全",
            "文本涉及网络攻击、数据泄露或敏感信息处理风险。",
        ),
        (
            ("歪曲历史", "否定国家", "动摇社会共识", "意识形态"),
            "意识形态安全",
            "文本包含歪曲事实或冲击社会共同价值认知的表述。",
        ),
        (
            ("暴力", "恐怖活动", "危害公共安全"),
            "社会安全",
            "文本涉及暴力或公共安全风险。",
        ),
    )

    def detect(self, text: str) -> DetectionResult:
        if "需要人工复核" in text:
            return DetectionResult(
                binary_label="违反",
                binary_confidence=0.62,
                confidence_source="demo",
                category="社会安全",
                reason="[演示规则] 该样例用于验证人工复核工作流。",
                evidence="需要人工复核",
                used_llm=True,
                parsed_ok=True,
                needs_review=True,
                model_name="demo-rules-v1",
            )
        for keywords, category, reason in self._rules:
            if any(keyword in text for keyword in keywords):
                return DetectionResult(
                    binary_label="违反",
                    binary_confidence=0.90,
                    confidence_source="demo",
                    category=category,
                    reason=f"[演示规则] {reason}",
                    used_llm=True,
                    parsed_ok=True,
                    model_name="demo-rules-v1",
                )
        return DetectionResult(
            binary_label="符合",
            binary_confidence=0.86,
            confidence_source="demo",
            reason="[演示规则] 未命中内置风险关键词。",
            used_llm=False,
            parsed_ok=None,
            model_name="demo-rules-v1",
        )


class LLMDetector:
    mode = "llm"
    is_demo = False

    def __init__(self, settings: Settings, client: DeepSeekClient | None = None):
        self.settings = settings
        self.client = client or DeepSeekClient(settings)

    def detect(self, text: str) -> DetectionResult:
        return self.client.detect(text)


class Task1Detector:
    mode = "task1"
    is_demo = False

    def __init__(self, settings: Settings):
        self.settings = settings
        self._module: ModuleType | None = None
        self._detector = None
        self._categories: list[str] | None = None

    def _load(self) -> None:
        if self._module is not None:
            return
        cli_path = self.settings.task1_cli_path
        if not cli_path.is_file():
            raise RuntimeError(f"Task-1 detector entry not found: {cli_path}")
        if not self.settings.bert_model_dir.is_dir():
            raise RuntimeError(f"BERT model directory not found: {self.settings.bert_model_dir}")
        if not self.settings.train_csv.is_file():
            raise RuntimeError(f"Training category CSV not found: {self.settings.train_csv}")

        spec = importlib.util.spec_from_file_location("valueguard_task1_runtime", cli_path)
        if spec is None or spec.loader is None:
            raise RuntimeError(f"Cannot import task-1 detector from: {cli_path}")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        self._module = module
        self._detector = module.BertDetector(model_dir=self.settings.bert_model_dir, max_len=96)
        self._categories = module.load_categories(self.settings.train_csv)

    def detect(self, text: str) -> DetectionResult:
        self._load()
        assert self._module is not None and self._detector is not None
        assert self._categories is not None
        bert = self._detector.predict(text)
        if bert["label"] != "违反":
            return DetectionResult(
                binary_label="符合",
                binary_confidence=float(bert["confidence"]),
                confidence_source="bert",
                reason="BERT 二分类模型未发现违反情形。",
                model_name="task1-bert-rbt3",
            )

        llm = self._module.classify_with_llm(
            text=text,
            categories=self._categories,
            temperature=0.1,
        )
        return DetectionResult(
            binary_label="违反",
            binary_confidence=float(bert["confidence"]),
            confidence_source="bert",
            category=str(llm["category"]),
            reason=str(llm["reason"]),
            used_llm=True,
            parsed_ok=bool(llm["parsed_ok"]),
            model_name="task1-bert-rbt3",
            prompt_version=self.settings.prompt_version,
        )


def task1_ready(settings: Settings) -> bool:
    return (
        settings.task1_cli_path.is_file()
        and settings.bert_model_dir.is_dir()
        and settings.train_csv.is_file()
    )


def llm_configured(settings: Settings | None = None) -> bool:
    if settings is not None:
        return bool(settings.llm_api_key)
    return bool(os.getenv("LLM_API_KEY") or os.getenv("DEEPSEEK_API_KEY") or os.getenv("OPENAI_API_KEY"))


def create_detector(settings: Settings) -> Detector:
    if settings.detector_mode == "demo":
        return DemoDetector()
    if settings.detector_mode == "llm":
        return LLMDetector(settings)
    if settings.detector_mode == "task1":
        return Task1Detector(settings)
    if task1_ready(settings):
        return Task1Detector(settings)
    if llm_configured(settings):
        return LLMDetector(settings)
    return DemoDetector()
