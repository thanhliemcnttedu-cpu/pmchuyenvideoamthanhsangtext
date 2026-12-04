"""Xuất kết quả ra .txt, .docx, .srt."""
import re
from pathlib import Path

from .formatter import CJK, Segment, capitalize_first

CUE_CHARS = 84       # tối đa 2 dòng x 42 ký tự
LINE_CHARS = 42
CUE_SECONDS = 6.0
CUE_PAUSE = 0.8
DEFAULT_HEADING = "NỘI DUNG GHI CHÉP"


def timestamp(seconds: float) -> str:
    ms = int(round(max(0.0, seconds) * 1000))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def split_cues(segments, words=None) -> list:
    """Chia thành khối phụ đề ngắn. `words` là [(start, end, text)] nếu có mốc theo từ."""
    if not words:
        words = []
        for seg in segments:
            parts = seg.text.split()
            if CJK.search(seg.text):
                parts = list(seg.text.strip())
            else:
                parts = [" " + p for p in parts]
            total = sum(len(p) for p in parts) or 1
            t = seg.start
            for p in parts:
                d = (seg.end - seg.start) * len(p) / total
                words.append((t, t + d, p))
                t += d
    cues, text, start, end = [], "", 0.0, 0.0

    def flush():
        nonlocal text
        if text.strip():
            cues.append(Segment(start, end, text.strip()))
        text = ""

    for w_start, w_end, w in words:
        if text and (len((text + w).strip()) > CUE_CHARS or w_end - start > CUE_SECONDS
                     or w_start - end > CUE_PAUSE):
            flush()
        if not text:
            start = w_start
        text += w
        end = w_end
        if text.rstrip().endswith((".", "?", "!", "。", "？", "！")) and len(text.strip()) > 15:
            flush()
    flush()
    if cues:
        cues[0].text = capitalize_first(cues[0].text)
    return cues


def wrap_cue(text: str) -> str:
    if len(text) <= LINE_CHARS:
        return text
    middle = len(text) // 2
    spaces = [m.start() for m in re.finditer(" ", text)]
    if not spaces:
        return text[:middle] + "\n" + text[middle:]
    cut = min(spaces, key=lambda i: abs(i - middle))
    return text[:cut] + "\n" + text[cut + 1:]


def to_srt(cues) -> str:
    return "".join(
        f"{i}\n{timestamp(c.start)} --> {timestamp(c.end)}\n{wrap_cue(c.text)}\n\n"
        for i, c in enumerate(cues, 1)
    )


def srt_to_text(srt: str) -> str:
    lines = [ln.strip() for ln in srt.splitlines()]
    return " ".join(ln for ln in lines if ln and not ln.isdigit() and "-->" not in ln)


def unique_path(folder: Path, stem: str, ext: str) -> Path:
    """Giữ tên trùng tên tệp gốc; nếu đã tồn tại thì thêm (1), (2)... để không ghi đè."""
    candidate = folder / f"{stem}.{ext}"
    n = 1
    while candidate.exists():
        candidate = folder / f"{stem} ({n}).{ext}"
        n += 1
    return candidate


def write_docx(path: Path, text: str, source: str, duration: float = 0.0,
               heading: str = DEFAULT_HEADING, show_source: bool = False):
    """Văn bản Word theo thể thức thông dụng: A4, Times New Roman 14, lề 2-2-3-2 cm,
    tiêu đề giữa trang, đoạn căn đều hai bên và thụt đầu dòng, đánh số trang."""
    from docx import Document
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.shared import Cm, Pt, RGBColor

    doc = Document()
    page = doc.sections[0]
    page.page_width, page.page_height = Cm(21), Cm(29.7)
    page.top_margin = page.bottom_margin = page.right_margin = Cm(2)
    page.left_margin = Cm(3)
    page.different_first_page_header_footer = True

    for name in ("Normal", "List Bullet"):
        style = doc.styles[name]
        style.font.name = "Times New Roman"
        style.element.get_or_add_rPr().get_or_add_rFonts().set(qn("w:eastAsia"), "Times New Roman")
        style.font.size = Pt(14)
        style.font.color.rgb = RGBColor(0, 0, 0)
        fmt = style.paragraph_format
        fmt.space_before, fmt.space_after, fmt.line_spacing = Pt(0), Pt(6), 1.15

    def centered(content, size, bold=False, italic=False, after=0):
        para = doc.add_paragraph()
        para.alignment = WD_ALIGN_PARAGRAPH.CENTER
        para.paragraph_format.space_after = Pt(after)
        run = para.add_run(content)
        run.font.size, run.bold, run.italic = Pt(size), bold, italic

    source = _xml_safe(source)
    heading = _xml_safe(heading.strip())
    if heading:
        centered(heading.upper(), 14, bold=True, after=2 if show_source else 14)
    if show_source:
        note = f"Nguồn: {source}"
        if duration:
            minutes, seconds = divmod(int(round(duration)), 60)
            note += f"  ·  Thời lượng: {minutes} phút {seconds:02d} giây"
        centered(note, 12, italic=True, after=14)

    number = page.footer.paragraphs[0]
    number.alignment = WD_ALIGN_PARAGRAPH.CENTER
    field = OxmlElement("w:fldSimple")
    field.set(qn("w:instr"), "PAGE")
    number._p.append(field)

    for chunk in re.split(r"\n{2,}", _xml_safe(text.strip())):
        para = None
        for line in chunk.split("\n"):
            if line.startswith("- "):
                item = doc.add_paragraph(line[2:], style="List Bullet")
                item.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
                para = None
            elif para is None:
                para = doc.add_paragraph(line)
                para.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
                para.paragraph_format.first_line_indent = Cm(1.27)
                if re.match(r"(?i)(kính )?thưa\b", line) and line.endswith("!"):
                    para.runs[0].bold = para.runs[0].italic = True
            else:
                para.add_run().add_break()
                para.add_run(line)
    doc.core_properties.title = heading or source
    doc.core_properties.author = ""
    doc.save(str(path))


def _xml_safe(s: str) -> str:
    return re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", s)


def write_output(path: Path, fmt: str, content: str, title: str, duration: float = 0.0,
                 heading: str = DEFAULT_HEADING, show_source: bool = False):
    """`content` là văn bản (txt/docx) hoặc nội dung SRT hoàn chỉnh (srt)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    if fmt == "docx":
        write_docx(path, content, title, duration, heading, show_source)
    else:
        # BOM để Notepad và trình phát video cũ trên Windows đọc đúng tiếng Việt
        path.write_text(content, encoding="utf-8-sig")
