"""Remember only confirmed word pairs and fixed context categories."""
import json
import re
import tempfile
from pathlib import Path
from threading import Lock

from .config import APP_DIR
from .context_terms import _CLAUSE_BREAK
from .learning import valid

STORE = APP_DIR / ".private" / "feedback.json"
TOPICS = {
    "finance": r"營收|營業收入|股價|財報|載板|台股|股票|毛利|獲利|本益比|股利",
    "dev": r"開發|程式|程序|python|github|專案|執行|模型|原始碼|程式碼",
    "research": r"論文|研究|通訊|檢索|規格|3\s*g\s*p\s*p|知識庫|文件問答|向量",
    "dictation": r"字典|熱詞|重複|辨識|校對|詞庫|語音",
}
EXCLUDE = r"政策|貨幣|央行|天氣|旅遊|機架|登錄檔|arm\b|處理器|拍攝影片|花園|R\s*語言"
CLAUSES = _CLAUSE_BREAK
WINDOW = 18
PERIOD = (r"(?:(?:去|今|明|本|上|下|前|這)(?:[一二兩三四五六七八九十\d]+)?"
          r"(?:個?月份?|個?季度?|年)|(?:第\s*)?[0-9零〇一二兩三四五六七八九十百]+"
          r"\s*(?:年|月份?|季度?))")
LEFT_ENTITY = (r"(?:比較|對比|分析|查詢|查一下|研究|評估|觀察|追蹤|查看|"
               r"看一下|看看|了解|檢查|使用|透過|請|讓|叫|用|關於|跟|和|與|及|、)")
RIGHT_CUES = {
    "revenue": r"營收|營業收入",
    "price": r"股價|本益比",
    "results": r"財報|毛利|獲利|股利",
    "tool": r"程式碼|程式|程序|專案|模型|原始碼|文件|軟體|工具",
    "research": r"論文|研究|檢索|規格|知識庫|文件問答|向量",
    "dictation": r"字典|熱詞|重複|辨識|校對|語音|詞庫",
    "verb": r"(?:幫我|處理|執行|分析|比較|使用|上傳|提交|推送|開發|進行)",
    "list": r"跟|和|與|及|、",
}
LEFT_KINDS = {"entity", "boundary", "attached"}
RIGHT_KINDS = set(RIGHT_CUES) | {"boundary", "attached"}
_lock = Lock()


def _context(text, word):
    # Latin names must not match a substring inside another Latin token.
    pattern = re.escape(word)
    if not word:
        return "", None
    if re.match(r"[A-Za-z0-9_+#-]", word):
        pattern = r"(?<![A-Za-z0-9_+#-])" + pattern
    if re.search(r"[A-Za-z0-9_+#-]$", word):
        pattern += r"(?![A-Za-z0-9_+#-])"
    hits = list(re.finditer(pattern, text))
    if len(hits) != 1 or text.count(word) != 1:
        return "", None
    hit = hits[0]
    left = re.split(CLAUSES, text[:hit.start()])[-1][-WINDOW:]
    right = re.split(CLAUSES, text[hit.end():])[0][:WINDOW]
    near = left + word + right
    domain = "" if re.search(EXCLUDE, near, re.I) else next(
        (k for k, v in TOPICS.items() if re.search(v, near, re.I)), "")
    # Recognize named-entity slots and nearby grammatical boundaries. Strip
    # only predefined time expressions so different reporting periods match.
    prefix = re.sub(rf"(?:\s*{PERIOD})+\s*$", "", left).rstrip()
    if not prefix or re.search(LEFT_ENTITY + r"\s*$", prefix):
        before = "entity"
    elif word[0].isascii() and left.endswith(" "):
        before = "boundary"
    else:
        before = "attached"
    suffix = re.sub(rf"^\s*(?:(?:的|在|於|{PERIOD})\s*){{0,4}}", "", right)
    after = next((k for k, v in RIGHT_CUES.items() if re.match(v, suffix, re.I)), None)
    if not after:
        after = "boundary" if not right.strip() or (word[-1].isascii() and right.startswith(" ")) else "attached"
    return domain, f"{before}:{after}"


def topic(text, word):
    return _context(text, word)[0]


def _valid_context(value):
    return isinstance(value, str) and value in {
        f"{left}:{right}" for left in LEFT_KINDS for right in RIGHT_KINDS
    }


def history(path):
    try:
        rows = json.loads(path.read_text("utf8"))
    except (OSError, ValueError, TypeError):
        return []
    if not isinstance(rows, list):
        return []
    result = []
    for row in rows:
        if not isinstance(row, dict) or not all(isinstance(row.get(k), str) and valid(row[k])
                                               for k in ("src", "dst")):
            continue
        if row["src"] == row["dst"] or row.get("topic") not in (*TOPICS, ""):
            continue
        if not all(type(row.get(k)) is int and row[k] >= 0 for k in ("yes", "no")):
            continue
        cleaned = {k: row[k] for k in ("src", "dst", "topic", "yes", "no")}
        if "context" in row:
            if not _valid_context(row["context"]) or type(row.get("last_accepted")) is not bool:
                continue
            cleaned.update(context=row["context"], last_accepted=row["last_accepted"])
        result.append(cleaned)
    return result


def _learnable(domain, scope):
    return bool(domain and scope and "attached" not in scope.split(":"))


def remember(text, src, dst, accept, path=STORE):
    if not (valid(src) and valid(dst) and src in text and src != dst):
        return False
    domain, scope = _context(text, src)
    if scope is None or (accept and not _learnable(domain, scope)):
        return False
    with _lock:
        rows = history(path)
        row = next((r for r in rows if (r["src"], r["dst"], r["topic"], r.get("context"))
                    == (src, dst, domain, scope)), None)
        if row is None:
            row = dict(src=src, dst=dst, topic=domain, context=scope, yes=0, no=0)
            rows.append(row)
        row["yes" if accept else "no"] += 1
        row["last_accepted"] = bool(accept)
        path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf8", dir=path.parent,
                                         suffix=".tmp", delete=False) as f:
            temp = Path(f.name)
            json.dump(rows, f, ensure_ascii=False)
        try:
            temp.replace(path)
        finally:
            temp.unlink(missing_ok=True)
    return True


def learned_pairs(text, path=STORE):
    """Match explicit feedback in a local grammatical and topical context."""
    decisions = {}
    for row in history(path):
        pair = row["src"], row["dst"]
        domain, scope = _context(text, row["src"])
        if scope is None or domain != row["topic"]:
            continue
        # Legacy approvals are too broad to grant editing permission. Legacy
        # rejections still protect the old topic until new feedback overrides it.
        if "context" not in row:
            if row["no"] > 0 and row["no"] >= row["yes"]:
                decisions.setdefault(pair, False)
        elif scope == row["context"]:
            if not row["last_accepted"]:
                decisions[pair] = False
            elif _learnable(domain, scope):
                decisions[pair] = True
    return ([pair for pair, accepted in decisions.items() if accepted],
            {pair for pair, accepted in decisions.items() if not accepted})
