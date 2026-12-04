"""Định dạng văn bản sau nhận dạng: ngắt đoạn, viết hoa, dấu câu, danh sách.

Toàn bộ dựa trên quy tắc (khoảng dừng âm thanh + từ khóa), chạy tức thì và không cần
tải thêm mô hình ngôn ngữ.
"""
import re
from dataclasses import dataclass

PARAGRAPH_PAUSE = 1.6      # giây im lặng đủ để sang đoạn mới
PARAGRAPH_WORDS = 75       # đoạn dài quá thì ngắt ở cuối câu

CJK = re.compile(r"[぀-ヿ㐀-鿿豈-﫿]")
END_PUNCT = ".?!…。？！"
SENTENCE_SPLIT = re.compile(r"(?<=[.?!…])\s+|(?<=[。？！])")

TOPIC_MARKERS = re.compile(
    r"^(tiếp theo|bên cạnh đó|ngoài ra|tóm lại|kết luận|về vấn đề|chuyển sang|"
    r"sang phần|phần tiếp|nội dung tiếp|kính thưa|thưa quý|xin chào|lời đầu tiên|sau đây|tiếp nối|"
    r"ngay bây giờ|xin mời quý|đến với|rất hân hạnh|địa chỉ|"
    r"next[,\s]|in conclusion|to summarize|to sum up|moving on|furthermore|finally[,\s])",
    re.IGNORECASE,
)

LIST_MARKERS = re.compile(
    r"^(thứ (nhất|hai|ba|tư|bốn|năm|sáu|bảy|tám|chín|mười)\b|"
    r"(một|hai|ba|bốn|năm|sáu|bảy|tám|chín|mười) là\b|"
    r"(first|second|third|fourth|fifth)(ly)?[,:]|"
    r"第[一二三四五六七八九十])",
    re.IGNORECASE,
)
LIST_CLOSERS = re.compile(r"^(cuối cùng( là)?\b|sau cùng( là)?\b|finally\b|lastly\b|最后)", re.IGNORECASE)

QUESTION_END = {
    "vi": re.compile(
        r"(\b(phải không|đúng không|được không|hay không|khỏe không|hả|chứ gì)|"
        r"\bcó\b(?:(?!\bchứ\b).){1,60}\bkhông|\bđã\b.{1,60}\bchưa)$",
        re.IGNORECASE,
    ),
}
EXCLAIM_START = {"vi": re.compile(r"^(trời ơi|ôi trời|chúc mừng)\b", re.IGNORECASE)}

# Lỗi hay gặp mà cụm bên trái gần như không bao giờ là tiếng Việt đúng. Luôn sửa khi tự động định dạng.
VI_COMMON_FIXES = [
    ("nhiều liều vui", "nhiều niềm vui"), ("chi ân", "tri ân"), ("lạng lẽ", "lặng lẽ"),
    ("đầy xây động", "đầy sôi động"), ("tiếp đối chương trình", "tiếp nối chương trình"),
    ("mà mình gắn bỏ", "mà mình gắn bó"), ("uy tính", "uy tín"), ("sứng đáng", "xứng đáng"),
    ("duyên ráng", "duyên dáng"), ("tầm đắt nhất", "tâm đắc nhất"),
]

# Từ mở câu: nếu mô hình viết hoa chúng ngay sau một chữ thường mà thiếu dấu chấm thì thêm dấu chấm
VI_STARTERS = re.compile(
    r"(?<=[a-zà-ỹđ]) (?=(?:Lời đầu tiên|Kính thưa|Hôm nay|Ngay bây giờ|Sau đây|Chúng ta|Chúng tôi|"
    r"Tiếp nối|Tiếp theo|Tuy nhiên|Vì vậy|Bên cạnh đó|Có những|Xin mời|Nhưng|Hãy)\b)")

# Lời thưa gửi đứng riêng một đoạn và kết thúc bằng dấu chấm than
VI_SALUTATION = re.compile(r"^(kính )?thưa\b.{0,200}\b(thân mến|các bạn|đại biểu|khách quý)[.!]$", re.IGNORECASE)

# Chỉ gồm các thay thế ít gây nhầm nghĩa; người dùng tự bật trong Cài đặt.
VI_NORMALIZE = [
    (r"\bhổng có\b", "không có"), (r"\bhông có\b", "không có"), (r"\bhổng phải\b", "không phải"),
    (r"\bhông phải\b", "không phải"), (r"\bhổng biết\b", "không biết"), (r"\bhông biết\b", "không biết"),
    (r"\bbi chừ\b", "bây giờ"), (r"\bbây chừ\b", "bây giờ"),
    (r"\bko\b", "không"), (r"\bđc\b", "được"), (r"\bmn\b", "mọi người"),
]


@dataclass
class Segment:
    start: float
    end: float
    text: str


@dataclass
class Block:
    text: str
    is_item: bool = False  # mục trong danh sách


def _keep_case(match, repl):
    return repl[0].upper() + repl[1:] if match.group(0)[0].isupper() else repl


def normalize_vietnamese(text: str) -> str:
    for pattern, repl in VI_NORMALIZE:
        text = re.sub(pattern, lambda m, r=repl: _keep_case(m, r), text, flags=re.IGNORECASE)
    return text


def capitalize_first(s: str) -> str:
    for i, ch in enumerate(s):
        if ch.isalpha():
            return s[:i] + ch.upper() + s[i + 1:]
        if ch.isdigit():
            break
    return s


def clean_spacing(s: str) -> str:
    s = re.sub(r"\s+", " ", s).strip()
    s = re.sub(r"\s+([,.;:?!…])", r"\1", s)
    return re.sub(r"([,;?!])(?=[^\W\d_])", lambda m: m.group(1) + ("" if CJK.search(s) else " "), s)


def fix_punctuation(sentence: str, language: str) -> str:
    s = sentence.strip()
    if not s:
        return s
    cjk = bool(CJK.search(s))
    if s[-1] in ",;:、，":
        s = s[:-1]
    if not s:
        return s
    if s[-1] not in END_PUNCT:
        s += "。" if cjk else "."
    if s[-1] == "." and not s.endswith(".."):
        body = s[:-1]
        q = QUESTION_END.get(language)
        e = EXCLAIM_START.get(language)
        if q and q.search(body):
            s = body + "?"
        elif e and e.search(body):
            s = body + "!"
    return s


def fix_common(text: str, language: str) -> str:
    return apply_replacements(text, VI_COMMON_FIXES) if language == "vi" else text


def _sentences(segments, language):
    """Ghép đoạn thô thành câu, nhớ khoảng dừng đứng trước mỗi câu."""
    result, buf, gap_before, last_end = [], "", 0.0, None

    def flush():
        nonlocal buf, gap_before
        text = clean_spacing(buf)
        if language == "vi":
            text = fix_common(VI_STARTERS.sub(". ", text), language)
        if text:
            parts = [p.strip() for p in SENTENCE_SPLIT.split(text) if p.strip()]
            for i, part in enumerate(parts):
                result.append((capitalize_first(fix_punctuation(part, language)), gap_before if i == 0 else 0.0))
        buf, gap_before = "", 0.0

    for seg in segments:
        text = seg.text.strip()
        if not text:
            continue
        gap = 0.0 if last_end is None else max(0.0, seg.start - last_end)
        if gap >= PARAGRAPH_PAUSE:
            flush()
            gap_before = gap
        if not buf:
            buf = text
        elif CJK.search(buf[-1]) or (CJK.search(text[0]) and buf[-1] in "。？！，、"):
            buf += text
        else:
            buf += " " + text
        last_end = seg.end
        if buf[-1] in END_PUNCT:
            flush()
    flush()
    return result


def build_blocks(segments, language: str = "", normalize: bool = False) -> list:
    sentences = _sentences(segments, language)
    is_list = sum(1 for s, _ in sentences if LIST_MARKERS.search(s)) >= 2
    blocks, para, words, in_list = [], [], 0, False

    def flush():
        nonlocal para, words
        if para:
            joiner = "" if CJK.search(para[-1]) else " "
            blocks.append(Block(joiner.join(para)))
        para, words = [], 0

    for sentence, gap in sentences:
        if normalize and language == "vi":
            sentence = capitalize_first(normalize_vietnamese(sentence))
        if is_list and (LIST_MARKERS.search(sentence) or (in_list and LIST_CLOSERS.search(sentence))):
            flush()
            blocks.append(Block(sentence, is_item=True))
            in_list = not LIST_CLOSERS.search(sentence)
            continue
        if in_list and gap < PARAGRAPH_PAUSE and not TOPIC_MARKERS.search(sentence)                 and not sentence.endswith(("?", "？")):
            # câu giải thích thêm cho mục danh sách đang mở
            blocks[-1].text += " " + sentence
            continue
        in_list = False
        if language == "vi" and VI_SALUTATION.match(sentence):
            flush()
            blocks.append(Block(sentence[:-1] + "!"))
            continue
        if para and (gap >= PARAGRAPH_PAUSE or TOPIC_MARKERS.search(sentence) or words >= PARAGRAPH_WORDS):
            flush()
        para.append(sentence)
        words += len(sentence) // 2 if CJK.search(sentence) else len(sentence.split())
    flush()
    return blocks


def blocks_to_text(blocks) -> str:
    out = []
    for i, b in enumerate(blocks):
        if i:
            out.append("\n" if b.is_item and blocks[i - 1].is_item else "\n\n")
        out.append(("- " if b.is_item else "") + b.text)
    return "".join(out)


def raw_text(segments) -> str:
    """Văn bản thô khi người dùng tắt tự động định dạng: mỗi đoạn nhận dạng một dòng."""
    return "\n".join(s.text.strip() for s in segments if s.text.strip())


def parse_replacements(text: str) -> list:
    """Từ điển sửa lỗi của người dùng: mỗi dòng "từ sai = từ đúng"."""
    rules = []
    for line in text.splitlines():
        wrong, sep, right = line.partition("=")
        if sep and wrong.strip() and right.strip():
            rules.append((wrong.strip(), right.strip()))
    return sorted(rules, key=lambda r: -len(r[0]))   # cụm dài được thay trước


def apply_replacements(text: str, rules) -> str:
    """Thay đúng nguyên từ, không phân biệt hoa thường; giữ chữ hoa đầu câu."""
    for wrong, right in rules:
        pattern = r"(?<!\w)" + r"\s+".join(map(re.escape, wrong.split())) + r"(?!\w)"
        text = re.sub(pattern, lambda m, r=right: _keep_case(m, r), text, flags=re.IGNORECASE)
    return text


def locate_words(text: str, words) -> list:
    """Tìm vị trí từng từ mô hình trả về trong văn bản đã định dạng.

    Trả về [(đầu, cuối, bắt đầu giây, kết thúc giây, độ tin cậy)]. Từ đã bị sửa thì bỏ qua.
    """
    found, cursor, lower = [], 0, text.lower()
    if len(lower) != len(text):
        return found
    for start, end, word, probability in words:
        core = word.strip().strip(".,;:?!…\"'()[]“”").lower()
        if not core:
            continue
        i = lower.find(core, cursor)
        if i < 0 or i - cursor > 200:
            continue
        cursor = i + len(core)
        found.append((i, cursor, start, end, probability))
    return found
