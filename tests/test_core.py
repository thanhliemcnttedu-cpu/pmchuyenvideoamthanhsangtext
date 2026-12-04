"""Kiểm thử phần lõi: quét tệp, định dạng văn bản, phụ đề, xuất tệp.

Chạy:  .venv/Scripts/python -m unittest discover tests
"""
import tempfile
import time
import unittest
import wave
from unittest import mock
from pathlib import Path

from aitranscribe import engine, exporter, formatter, progress, recorder
from aitranscribe.formatter import Segment as S
from aitranscribe.media import path_key, scan_folder


def fmt(segments, language="vi", **kw):
    return formatter.blocks_to_text(formatter.build_blocks(segments, language, **kw))


class MediaTests(unittest.TestCase):
    def test_recursive_scan_filters_system_and_other_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sub = root / "Con_nguoi_AI"
            sub.mkdir()
            (root / ".an").mkdir()
            for name in ("a.mp3", "b.MP3", "c.mp3", "ghi.txt", "anh.jpg", "Thumbs.db", ".DS_Store",
                         "._a.mp3", ".an/x.mp3"):
                (root / name).write_bytes(b"x")
            for name in ("d.mp4", "e.mp4"):
                (sub / name).write_bytes(b"x")
            names = sorted(p.name for p in scan_folder(root))
            self.assertEqual(names, ["a.mp3", "b.MP3", "c.mp3", "d.mp4", "e.mp4"])

    def test_same_file_has_same_key(self):
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / "a.mp3"
            f.write_bytes(b"x")
            self.assertEqual(path_key(f), path_key(Path(tmp) / "." / "a.mp3"))


class ModelPathTests(unittest.TestCase):
    def test_bundled_model_is_preferred_only_when_complete(self):
        with tempfile.TemporaryDirectory() as tmp,                 mock.patch.object(engine, "bundled_models_dir", lambda: Path(tmp) / "app"),                 mock.patch.object(engine, "data_dir", lambda: Path(tmp) / "user"):
            self.assertEqual(engine.model_path("small"), Path(tmp) / "user" / "models" / "small")
            bundled = Path(tmp) / "app" / "small"
            bundled.mkdir(parents=True)
            (bundled / "model.bin").write_bytes(b"x")
            self.assertFalse(engine.model_ready("small"))
            (bundled / ".complete").write_text("ok")
            self.assertEqual(engine.model_path("small"), bundled)
            self.assertTrue(engine.model_ready("small"))


class FormatterTests(unittest.TestCase):
    def test_capitalize_and_final_period(self):
        self.assertEqual(fmt([S(0, 1, " xin chào các bạn")]), "Xin chào các bạn.")

    def test_pause_makes_new_paragraph(self):
        out = fmt([S(0, 1, "Câu một."), S(1.1, 2, "Câu hai."), S(6, 7, "Câu ba.")])
        self.assertEqual(out, "Câu một. Câu hai.\n\nCâu ba.")

    def test_sentence_split_across_segments(self):
        out = fmt([S(0, 1, "Hôm nay chúng ta"), S(1.1, 2, "họp về kế hoạch. sau đó nghỉ")])
        self.assertEqual(out, "Hôm nay chúng ta họp về kế hoạch. Sau đó nghỉ.")

    def test_question_mark(self):
        self.assertEqual(fmt([S(0, 1, "anh có khỏe không.")]), "Anh có khỏe không?")
        self.assertEqual(fmt([S(0, 1, "Anh đã ăn cơm chưa")]), "Anh đã ăn cơm chưa?")
        self.assertEqual(fmt([S(0, 1, "Tôi nói là có chứ không.")]), "Tôi nói là có chứ không.")
        self.assertEqual(fmt([S(0, 1, "Chúng tôi không đồng ý.")]), "Chúng tôi không đồng ý.")

    def test_numbers_are_not_split(self):
        self.assertEqual(fmt([S(0, 1, "Tỷ lệ là 3.5 phần trăm.")]), "Tỷ lệ là 3.5 phần trăm.")

    def test_list(self):
        out = fmt([S(0, 1, "Có ba nguyên nhân chính."), S(1, 2, "Thứ nhất là giá."),
                   S(2, 3, "Thứ hai là chất lượng."), S(3, 4, "Cuối cùng là dịch vụ."),
                   S(4, 5, "Xin cảm ơn.")])
        self.assertEqual(out, "Có ba nguyên nhân chính.\n\n- Thứ nhất là giá.\n- Thứ hai là chất lượng."
                              "\n- Cuối cùng là dịch vụ.\n\nXin cảm ơn.")

    def test_question_after_list_is_not_part_of_last_item(self):
        out = fmt([S(0, 1, "First, design."), S(1, 2, "Second, test."), S(2, 3, "Any questions?")], "en")
        self.assertEqual(out, "- First, design.\n- Second, test.\n\nAny questions?")

    def test_single_marker_is_not_a_list(self):
        self.assertNotIn("- ", fmt([S(0, 1, "Thứ hai tôi đi làm.")]))

    def test_chinese_has_no_inserted_spaces(self):
        self.assertEqual(fmt([S(0, 1, "今天天气很好。"), S(1, 2, "我们开会。")], "zh"), "今天天气很好。我们开会。")

    def test_normalize_is_optional(self):
        seg = [S(0, 1, "Tui hổng có đi.")]
        self.assertEqual(fmt(seg), "Tui hổng có đi.")
        self.assertEqual(fmt(seg, normalize=True), "Tui không có đi.")

    def test_long_text_is_broken_into_paragraphs(self):
        segs = [S(i, i + 1, "Đây là một câu có khoảng chín từ để thử.") for i in range(40)]
        self.assertGreater(len(fmt(segs).split("\n\n")), 2)


class ExportTests(unittest.TestCase):
    def test_timestamp(self):
        self.assertEqual(exporter.timestamp(3661.2345), "01:01:01,234")
        self.assertEqual(exporter.timestamp(59.9999), "00:01:00,000")

    def test_cues_are_short_and_ordered(self):
        segs = [S(0, 30, " " + "một hai ba bốn năm sáu bảy tám chín mười " * 8)]
        cues = exporter.split_cues(segs)
        self.assertGreater(len(cues), 4)
        for a, b in zip(cues, cues[1:]):
            self.assertLessEqual(a.end, b.start + 1e-6)
        self.assertTrue(all(len(c.text) <= exporter.CUE_CHARS for c in cues))
        srt = exporter.to_srt(cues)
        self.assertTrue(srt.startswith("1\n00:00:00,000 --> "))
        self.assertIn("một hai ba", exporter.srt_to_text(srt))

    def test_unique_path_does_not_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            first = exporter.unique_path(Path(tmp), "hop_ngay", "txt")
            self.assertEqual(first.name, "hop_ngay.txt")
            first.write_text("x")
            self.assertEqual(exporter.unique_path(Path(tmp), "hop_ngay", "txt").name, "hop_ngay (1).txt")

    def test_docx_and_txt(self):
        from docx import Document
        with tempfile.TemporaryDirectory() as tmp:
            docx = Path(tmp) / "a.docx"
            exporter.write_output(docx, "docx", "Đoạn một.\n\n- Ý một.\n- Ý hai.", "a.mp3")
            paragraphs = Document(str(docx)).paragraphs
            self.assertEqual([p.text for p in paragraphs],
                             ["NỘI DUNG GHI CHÉP", "Đoạn một.", "Ý một.", "Ý hai."])
            self.assertEqual(paragraphs[2].style.name, "List Bullet")
            exporter.write_output(docx, "docx", "Nội dung.", "a.mp3", 65, "", True)
            self.assertEqual([p.text for p in Document(str(docx)).paragraphs],
                             ["Nguồn: a.mp3  ·  Thời lượng: 1 phút 05 giây", "Nội dung."])
            txt = Path(tmp) / "a.txt"
            exporter.write_output(txt, "txt", "Tiếng Việt", "a.mp3")
            self.assertEqual(txt.read_text(encoding="utf-8-sig"), "Tiếng Việt")

class CorrectionTests(unittest.TestCase):
    def test_replacements_match_whole_words_and_keep_capital(self):
        rules = formatter.parse_replacements("duyên ráng = duyên dáng\nquản bạ = Quản Bạ\ndòng lỗi\nca = cả")
        out = formatter.apply_replacements("Duyên ráng ở quản bạ, ca cao.", rules)
        self.assertEqual(out, "Duyên dáng ở Quản Bạ, cả cao.")
        self.assertEqual(formatter.apply_replacements("cam", [("ca", "cả")]), "cam")

    def test_locate_words_follows_formatted_text(self):
        words = [(0, 1, " xin", 0.9), (1, 2, " chào", 0.2), (2, 3, " bạn.", 0.8)]
        found = formatter.locate_words("Xin chào bạn.", words)
        self.assertEqual([(a, b) for a, b, *_ in found], [(0, 3), (4, 8), (9, 12)])


class SpeechLayoutTests(unittest.TestCase):
    def test_salutation_stands_alone_and_missing_periods_are_added(self):
        out = fmt([S(0, 9, "Kính thưa quý vị đại biểu, toàn thể khán giả thân mến Lời đầu tiên cho phép tôi "
                           "gửi lời chúc nhiều liều vui Hôm nay chúng ta cùng hội tụ")])
        self.assertEqual(out, "Kính thưa quý vị đại biểu, toàn thể khán giả thân mến!\n\n"
                              "Lời đầu tiên cho phép tôi gửi lời chúc nhiều niềm vui. Hôm nay chúng ta cùng hội tụ.")

    def test_no_line_breaks_inside_a_long_sentence(self):
        self.assertNotIn("\n", fmt([S(0, 60, "một hai ba bốn năm, " * 40)]))

    def test_fixes_are_vietnamese_only(self):
        self.assertEqual(fmt([S(0, 1, "Chi ân.")], "en"), "Chi ân.")
        self.assertEqual(fmt([S(0, 1, "Chi ân.")]), "Tri ân.")


class HintTests(unittest.TestCase):
    def test_punctuation_hint_only_for_vietnamese_with_formatting(self):
        self.assertIn("Xin chào", engine.build_hotwords("vi", "", True))
        self.assertTrue(engine.build_hotwords("vi", "Đồng Văn,\n Quản Bạ", True).endswith("Đồng Văn, Quản Bạ"))
        self.assertEqual(engine.build_hotwords("vi", "Đồng Văn", False), "Đồng Văn")
        self.assertIsNone(engine.build_hotwords("en", "", True))
        self.assertIsNone(engine.build_hotwords(None, " ", True))


class ProgressTests(unittest.TestCase):
    def test_smooth_progress_never_goes_back_or_passes_ceiling(self):
        now = [0.0]
        s = progress.Smooth(clock=lambda: now[0])
        s.set(0.2, 0.6, 10, 30)
        seen = []
        for t in (0, 2, 5, 10, 100):
            now[0] = t
            seen.append(s.value())
        self.assertEqual(seen, sorted(seen))
        self.assertLessEqual(seen[-1], 0.6)
        s.set(0.4, 0.8, 10)
        self.assertGreaterEqual(s.value(), seen[-1])
        self.assertEqual(progress.span_text(125), "2 phút 05 giây")


class FakeMic:
    def __init__(self, chunks=20):
        self.left = chunks

    def open(self):
        pass

    def read(self):
        if not self.left:
            return b""
        self.left -= 1
        return b"\x00\x20" * 1600

    def drain(self):
        return b""

    def close(self):
        pass


class RecorderTests(unittest.TestCase):
    def test_records_valid_wav(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = recorder.Recorder(Path(tmp) / "a.wav", FakeMic(20))
            r.start()
            deadline = time.time() + 5
            while r.seconds < 2.0 and time.time() < deadline:
                time.sleep(0.02)
            r.stop()
            self.assertEqual(r.error, "")
            with wave.open(str(r.path), "rb") as w:
                self.assertEqual((w.getframerate(), w.getnframes()), (16000, 32000))
            self.assertGreater(r.peak, 0.5)
            self.assertEqual(recorder.level_of(b"\x00\x00" * 100), 0.0)

    def test_never_overwrites_existing_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "a.wav"
            target.write_bytes(b"cu")
            with self.assertRaises(recorder.RecordError):
                recorder.Recorder(target, FakeMic()).start()
            self.assertEqual(target.read_bytes(), b"cu")


if __name__ == "__main__":
    unittest.main()
