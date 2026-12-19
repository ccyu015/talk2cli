"""Common path for interactive dictation, mic checks and offline replay."""
from dataclasses import dataclass
import re


@dataclass(frozen=True)
class Recognition:
    text: str
    seconds: float
    backend: str
    segments: tuple = ()


@dataclass(frozen=True)
class Result:
    recognition: Recognition
    text: str
    polish_seconds: float


def safe_change(source, target):
    protected = r"\d+(?:[.,:/]\d+)*|[零〇一二三四五六七八九十百千萬億兩]+|不要|不用|不得|禁止|不|沒|無|未|別|勿|非|never\b|\bno\b|\bnot\b|n't"
    def tokens(s):
        return re.findall(protected, s.casefold())
    return bool(target.strip()) and tokens(source) == tokens(target) and len(target) >= len(source)*0.7


def process(path, cfg, worker, polisher, words, trace=None):
    result = worker.recognize(path, words.build_initial_prompt(cfg.initial_prompt))
    if trace is not None:
        trace.update(raw_text=result.text, segments=result.segments)
    if not result.text:
        return Result(result, "", 0.)
    replacements = words.merged_replacements(cfg.custom_replacements)
    text, seconds, _ = polisher.polish(result.text, extra_replacements=replacements, trace=trace, vocabulary=words.terms())
    return Result(result, text, seconds)
