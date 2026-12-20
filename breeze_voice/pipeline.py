"""Common path for interactive dictation, mic checks and offline replay."""
from dataclasses import dataclass
import re
import unicodedata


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
    suggestions: tuple = ()


_NUMBER = r"[\d零〇一二三四五六七八九十百千萬万億亿兆兩两]+"
# Preserve the distinction between an A-not-A question and a refusal.
_QUESTION = r"能不能|會不會|会不会|要不要|可不可以|行不行|好不好|是不是|有沒有|有没有|該不該|该不该|對不對|对不对|能否|是否|可否"
_PROTECTED = re.compile(
    rf"(?:{_QUESTION})|"
    rf"百分點|百分比|(?:百分之|千分之|萬分之|万分之)?(?:[+\-±正負负]\s*)?"
    rf"(?:{_NUMBER}(?:\s*[.,:/點点]\s*{_NUMBER})*|\.\s*{_NUMBER})"
    r"(?:\s*(?:%|‰|‱|趴|百分點|百分比|美元|元|股|張|张|手|倍|(?:percent|bps?)(?![a-z])))?"
    r"|百分之|千分之|萬分之|万分之|[%‰‱$€£¥<>=≤≥≠]|[+±負负正-](?=\s*[$€£¥])"
    r"|不要|不用|不得|禁止|避免|取消|拒絕|拒绝|不|沒|没|無|无|未|別|别|勿|非|否"
    r"|買進|買入|買回|賣出|賣掉|卖出|買|买|賣|卖|做多|做空|加碼|減碼|漲|跌|獲利|虧損"
    r"|增加|減少|上升|下降|正號|負號|正數|負數"
    r"|(?<![a-z])(?:never|no|not|without|cannot|buy|buys|buying|bought|sell|sells|selling|sold|"
    r"plus|minus|positive|negative)(?![a-z])|n't"
)


def protected_tokens(text):
    normalized = unicodedata.normalize("NFKC", text).casefold().replace("−", "-").replace("’", "'")
    return [re.sub(r"\s+", "", token) for token in _PROTECTED.findall(normalized)]


def safe_change(source, target):
    if digits(source) and digits(source) == digits(target):
        return True
    return (bool(target.strip()) and protected_tokens(source) == protected_tokens(target)
            and len(target) >= len(source)*0.7)


def invalid(text):
    return not text.strip() or bool(re.search(r"<asr_text>|<\|[^>]+\|>", text, re.I))


def digits(text):
    compact = re.sub(r"[\s、，。]", "", text)
    if re.fullmatch(r"[零〇一二三四五六七八九0-9]+", compact):
        return compact.translate(str.maketrans("零〇一二三四五六七八九", "00123456789"))
    return ""


def suspicious(result, duration):
    # Short, densely decoded speech can lose syllables even when the mean
    # log probability is well above the general rejection threshold.
    if 0 < duration <= 4:
        compact = re.sub(r"[\s，。！？、,.!?]", "", result.text)
        if re.search(rf"{_QUESTION}|不要|不能|不可以|禁止|別再|勿", compact):
            return True
        if len(compact) >= 4 * duration and any(
                seg["avg_logprob"] < -.35 for seg in result.segments):
            return True
    return (invalid(result.text) or bool(digits(result.text))
            or any(seg["avg_logprob"] < -1 or seg["no_speech_prob"] > .6
                   for seg in result.segments)
            or (0 < duration < 2 and len(result.text) > 12)
            or (duration >= 5 and len(result.text.strip()) <= 2))


def verify(worker, original, path):
    if original is None:
        return worker.recognize(path, verify=True)
    from .audio_recorder import save_wav_16k
    from .temp_audio import scratch_path, discard
    # With pre-gain audio, path is the caller's scratch WAV (app or replay).
    raw = scratch_path(path.parent)
    try:
        save_wav_16k(original, raw)
        return worker.recognize(raw, verify=True)
    finally:
        discard(raw)


def process(path, cfg, worker, polisher, words, trace=None, *, original=None, duration=0):
    from .config import AppConfig
    prompt = words.build_initial_prompt(cfg.initial_prompt)
    # Only use the alternate wording for medium-length local clips with hotwords.
    # Preserve user prompts, API payloads and the separate Qwen ASR path.
    if (cfg.asr_backend == "local" and 5 <= duration <= 20
            and cfg.initial_prompt == AppConfig.initial_prompt and words.terms()):
        prompt = "以下是台灣繁體中文口述內容，包含標點符號。" + words.build_initial_prompt("")
    result = worker.recognize(path, prompt)
    if trace is not None:
        trace.update(raw_text=result.text, segments=result.segments)
    alternative = ""
    second_failed = False
    if cfg.second_pass and result.backend == "local" and suspicious(result,duration):
        try:
            second = verify(worker,original,path)
            if trace is not None:
                trace.update(second_seconds=second.seconds, second_text=second.text)
            if invalid(second.text):
                second_failed = True
                if trace is not None:
                    trace.update(second_error="InvalidText")
            else:
                a, b = result.text, second.text
                if a != b and not (digits(a) and digits(a) == digits(b)):
                    alternative = b
        except Exception as exc:
            second_failed = True
            if trace is not None:
                trace.update(second_error=type(exc).__name__)
    if invalid(result.text):
        return Result(result, "", 0., alternative, bool(alternative or result.text))
    replacements = words.merged_replacements(cfg.custom_replacements)
    suggestions = []
    text, seconds, _ = polisher.polish(result.text, extra_replacements=replacements,
                                      trace=trace, vocabulary=words.terms(), suggestions=suggestions)
    hold = bool(alternative and (digits(result.text) or digits(alternative)
                or not safe_change(result.text, alternative)
                or not safe_change(alternative, result.text)))
    hold = hold or (second_failed and bool(protected_tokens(result.text)))
    return Result(result, text, seconds, alternative, hold, tuple(suggestions))
