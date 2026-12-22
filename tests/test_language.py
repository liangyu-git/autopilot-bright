"""Which language the strip speaks: how it tells one, and whose phrases it uses."""

import re
import unittest

from helpers import ROOT

import flight

TRADITIONAL = """讓使用者可以匯出、匯入和分享筆記。登入頁面的按鈕點了沒有反應，請檢查網路斷線時的錯誤訊息，並在設定裡新增一個
開關。後台的報表載入很慢，希望資料庫查詢加上快取；萬一失敗，要告訴使用者原因、下一步該怎麼做。台灣與香港的客戶用同一套介面，
只是幣別不同，優惠券的規則由行銷團隊決定。測試請涵蓋購物車、結帳、退款與發票，還有手機版的樣式，機器人留言要能過濾。"""


class SimplifiedTest(unittest.TestCase):
    def test_an_ordinary_request_tells_the_two_apart(self):
        for text in ("让用户可以导出、导入和分享笔记", "添加导出按钮", "修复登录页的错误提示"):
            self.assertEqual(flight.language_of(text), "zh-Hans", text)
        for sentence in re.split("[。；]", TRADITIONAL):
            if sentence.strip():
                self.assertEqual(flight.language_of(sentence), "zh-Hant", sentence)

    def test_no_marker_is_a_traditional_character_too(self):
        for char in flight.SIMPLIFIED:
            with self.assertRaises(UnicodeEncodeError, msg=char):
                char.encode("big5")

    def test_the_strip_and_the_scripts_know_the_same_characters(self):
        text = (ROOT / "hooks/flight/strip.ts").read_text(encoding="utf-8")
        self.assertEqual(set(re.search(r"SIMPLIFIED = /\[(\w+)\]/", text).group(1)), flight.SIMPLIFIED)


class OwnWordsTest(unittest.TestCase):
    def words(self, spoken, saved):
        return flight.fresh({"flight": {"language": saved, "words": {"landed": "x"}}}, spoken)["words"]

    def test_a_persons_own_phrases_are_for_their_language_only(self):
        for spoken, saved in (("pt-BR", "pt"), ("zh-Hant", "zh-TW"), ("en", None), ("en-GB", None), ("zh-CN", "zh-Hans"),
                              (None, "pt")):
            self.assertEqual(self.words(spoken, saved), {"landed": "x"}, (spoken, saved))
        for spoken, saved in (("en", "pt"), ("zh-Hant", "pt"), ("zh-Hant", "zh-Hans"), ("ja", None)):
            self.assertEqual(self.words(spoken, saved), {}, (spoken, saved))


if __name__ == "__main__":
    unittest.main()
