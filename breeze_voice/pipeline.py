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
    alternative: str = ""
    hold: bool = False


def safe_change(source, target):
    protected = r"\d+(?:[.,:/]\d+)*|[零〇一二三四五六七八九十百千萬億兩]+|不要|不用|不得|禁止|不|沒|無|未|別|勿|非|never\b|\bno\b|\bnot\b|n't"
    def tokens(s):
        return re.findall(protected, s.casefold())
    return bool(target.strip()) and tokens(source) == tokens(target) and len(target) >= len(source)*0.7


def invalid(text):
    return not text.strip() or bool(re.search(r"<asr_text>|<\|[^>]+\|>", text, re.I))


def digits(text):
    compact = re.sub(r"[\s、，。]", "", text)
    if re.fullmatch(r"[零〇一二三四五六七八九0-9]+", compact):
        return compact.translate(str.maketrans("零〇一二三四五六七八九", "00123456789"))
    return ""


def suspicious(result, duration):
    return (invalid(result.text) or bool(digits(result.text))
            or any(seg["avg_logprob"] < -1 or seg["no_speech_prob"] > .6
                   for seg in result.segments)
            or (0 < duration < 2 and len(result.text) > 12)
            or (duration >= 5 and len(result.text.strip()) <= 2))


def verify(worker, original, path):
    if original is None:
        return worker.recognize(path, verify=True)
    from tempfile import TemporaryDirectory
    from pathlib import Path
    from .audio_recorder import save_wav_16k
    with TemporaryDirectory() as tmp:
        raw = Path(tmp)/"raw.wav"
        save_wav_16k(original,raw)
        return worker.recognize(raw, verify=True)


def process(path, cfg, worker, polisher, words, trace=None, *, original=None, duration=0):
    result = worker.recognize(path, words.build_initial_prompt(cfg.initial_prompt))
    if trace is not None:
        trace.update(raw_text=result.text, segments=result.segments)
    alternative = ""
    if cfg.second_pass and result.backend == "local" and suspicious(result,duration):
        try:
            second = verify(worker,original,path)
            if trace is not None:
                trace.update(second_seconds=second.seconds, second_text=second.text)
            if not invalid(second.text):
                a, b = result.text, second.text
                if a != b and not (digits(a) and digits(a) == digits(b)):
                    alternative = b
        except Exception as exc:
            if trace is not None:
                trace.update(second_error=type(exc).__name__)
    if invalid(result.text):
        return Result(result, "", 0., alternative, bool(alternative or result.text))
    replacements = words.merged_replacements(cfg.custom_replacements)
    text, seconds, _ = polisher.polish(result.text, extra_replacements=replacements,
                                      trace=trace, vocabulary=words.terms())
    hold = bool(alternative and (digits(result.text) or digits(alternative)
                or not safe_change(result.text, alternative)
                or not safe_change(alternative, result.text)))
    return Result(result, text, seconds, alternative, hold)
