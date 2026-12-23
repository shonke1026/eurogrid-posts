"""Tests for check_post.py.  Run: python3 -m unittest scripts/test_check_post.py"""
import json
import pathlib
import subprocess
import sys
import tempfile
import unittest

SCRIPT = pathlib.Path(__file__).with_name("check_post.py")


def run(*args):
    r = subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


class Usage(unittest.TestCase):
    def test_no_args(self):
        self.assertEqual(run()[0], 2)

    def test_one_arg(self):
        self.assertEqual(run("x")[0], 2)

    def test_too_many_args(self):
        self.assertEqual(run("x", "a", "b")[0], 2)

    def test_unknown_kind(self):
        code, out = run("tiktokk", "本文")
        self.assertEqual(code, 2)
        self.assertIn("知らない種類", out)

    def test_empty_text(self):
        self.assertEqual(run("threads", "  ")[0], 2)

    def test_missing_note_body_file(self):
        self.assertEqual(run("note-body", "/nonexistent/body.html")[0], 2)

    def test_missing_folder(self):
        self.assertEqual(run("folder", "/nonexistent/folder")[0], 2)

    def test_empty_folder(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(run("folder", d)[0], 2)

    def test_json_list(self):
        with tempfile.TemporaryDirectory() as d:
            pathlib.Path(d, "post.json").write_text("[]")
            self.assertEqual(run("folder", d)[0], 2)

    def test_not_utf8(self):
        with tempfile.TemporaryDirectory() as d:
            pathlib.Path(d, "post.json").write_bytes(b"\xff\xfe{")
            self.assertEqual(run("folder", d)[0], 2)

    def test_broken_json(self):
        with tempfile.TemporaryDirectory() as d:
            pathlib.Path(d, "post.json").write_text("{")
            self.assertEqual(run("folder", d)[0], 2)


class Text(unittest.TestCase):
    def test_x_ok(self):
        self.assertEqual(run("x", "小椋藍選手" * 10)[0], 0)

    def test_x_too_long(self):
        self.assertEqual(run("x", "あ" * 141)[0], 1)

    # X の出典の返信は、媒体名と出典の URL を1媒体1行で直接書く（2026-12-01 運営者決定、platforms/x.md）
    def test_x_source_with_url_ok(self):
        self.assertEqual(run("x-source", "出典：\nMOTOSAN https://www.motosan.es/a\nOA Sport https://www.oasport.it/b")[0], 0)
        self.assertEqual(run("x-source", "出典：英語の Crash ライブ（12/1） https://www.crash.net/a")[0], 0)

    def test_x_source_long_url_counts_23(self):
        # URL は長さに関係なく23。長い URL でも 280 を超えない
        code, out = run("x-source", "出典：\nOA Sport https://www.oasport.it/" + "a" * 300)
        self.assertEqual(code, 0, out)
        self.assertIn("X: 39/280", out)

    def test_x_source_old_names_only_ng(self):
        # 旧形（媒体名だけ＋「URLはThreadsの同じ投稿の返信に」）は飛び先がないので NG
        self.assertEqual(run("x-source", "出典：Motorsport スペイン版（11/12）。URLはThreadsの同じ投稿の返信に")[0], 1)

    def test_x_source_url_without_name(self):
        self.assertEqual(run("x-source", "出典：https://example.com/a")[0], 1)

    def test_x_source_threads_url(self):
        for u in ("https://www.threads.net/@eurogrid_jp/post/abc", "https://www.threads.com/@eurogrid_jp/post/abc"):
            self.assertEqual(run("x-source", "出典：\nThreads " + u)[0], 1, u)

    def test_x_source_domain(self):
        self.assertEqual(run("x-source", "出典：\nCrash.net https://www.crash.net/a")[0], 1)

    def test_x_source_domain_followed_by_japanese(self):
        self.assertEqual(run("x-source", "出典：\nMotorsport.com日本版 https://jp.motorsport.com/a")[0], 1)
        self.assertEqual(run("x-source", "出典：\nCrash.netの記事 https://www.crash.net/a")[0], 1)

    def test_x_source_domain_upper_and_other_tld(self):
        for t in ("CRASH.NET", "youtu.be/abc", "autosport.co.uk", "motorsport.tv"):
            self.assertEqual(run("x-source", f"出典：\n{t} https://example.com/a")[0], 1, t)

    def test_x_weight_domain_counts_23(self):
        # 「Motorsport.com」はリンク扱いで23。全角136字＋リンクで 272+23 > 280
        self.assertEqual(run("x", "あ" * 136 + "Motorsport.com日本版")[0], 1)

    def test_tiktok_amazon(self):
        self.assertEqual(run("tiktok", "https://amzn.to/abc")[0], 1)
        self.assertEqual(run("tiktok", "本文")[0], 0)

    def test_instagram_fullwidth_tags(self):
        self.assertEqual(run("instagram", "本文 ＃a ＃b ＃c")[0], 0)

    # URL の後ろに文字を続けない（URL は行末まで）（2026-12-03 ユーロ決定、platforms/x.md）
    def test_x_source_text_after_url_ng(self):
        for t in ("出典：\nOA Sport https://www.oasport.it/a（12/1）",
                  "出典：\nOA Sport https://www.oasport.it/a。",
                  "出典：\nOA Sport https://www.oasport.it/a 12/1の記事",
                  "出典：\nOA Sport https://www.oasport.it/a MOTOSAN https://www.motosan.es/b"):
            self.assertEqual(run("x-source", t)[0], 1, t)

    def test_x_source_url_at_line_end_ok(self):
        self.assertEqual(run("x-source", "出典：\nOA Sport https://www.oasport.it/a  \nMOTOSAN https://www.motosan.es/b")[0], 0)

    def test_x_source_one_medium_two_urls_ok(self):
        # 1媒体に URL が2つのときは、媒体名の修飾を変えて2行にする（2026-12-03 ユーロ決定）
        t = "出典：\n英語の Crash ライブ（12/1） https://www.crash.net/a\n英語の Crash 記事（12/1） https://www.crash.net/b"
        self.assertEqual(run("x-source", t)[0], 0)

    def test_x_source_at(self):
        self.assertEqual(run("x-source", "出典：\n@motogp https://www.motogp.com/a")[0], 1)

    def test_threads_hash(self):
        self.assertEqual(run("threads", "本文 #MotoGP")[0], 1)

    def test_threads_long(self):
        self.assertEqual(run("threads", "あ" * 501)[0], 1)

    def test_amazon_in_post(self):
        self.assertEqual(run("threads", "https://www.amazon.co.jp/dp/4087211649")[0], 1)

    def test_instagram_tags(self):
        self.assertEqual(run("instagram", "本文 #a #b #c")[0], 0)
        self.assertEqual(run("instagram", "本文 #a")[0], 1)

    def test_note_title_flag(self):
        self.assertEqual(run("note-title", "🇪🇸🇮🇹 論調比較")[0], 1)
        self.assertEqual(run("note-title", "スペイン×イタリア 論調比較")[0], 0)

    def test_note_body(self):
        with tempfile.TemporaryDirectory() as d:
            p = pathlib.Path(d, "b.html")
            p.write_text('<p>https://www.amazon.co.jp/dp/4087211649?tag=eurogridjp-22</p>')
            self.assertEqual(run("note-body", str(p))[0], 1)
            p.write_text('※この記事にはアフィリエイトリンク（PR）が含まれます。'
                         '<p>https://www.amazon.co.jp/dp/4087211649?tag=eurogridnote-22</p>'
                         'Amazonのアソシエイトとして、Eurogridは適格販売により収入を得ています。')
            self.assertEqual(run("note-body", str(p))[0], 0)

    # PR 表記があれば、末尾のアソシエイト表示も必須（2026-12-23 ユーロOK）。HTML・Markdown・「■」見出しのどれでも文字列で効く
    PR = "※この記事にはアフィリエイトリンク（PR）が含まれます。"
    ASSOC = "Amazonのアソシエイトとして、Eurogridは適格販売により収入を得ています。"
    BODIES = {"html": "<h2>見出し</h2><p>本文</p>", "md": "## 見出し\n\n本文\n", "square": "■見出し\n本文\n"}

    def note_body(self, text, name="b.md"):
        with tempfile.TemporaryDirectory() as d:
            p = pathlib.Path(d, name)
            p.write_text(text)
            return run("note-body", str(p))

    def test_note_body_pr_without_assoc_ng(self):
        for k, body in self.BODIES.items():
            code, out = self.note_body(self.PR + "\n" + body)
            self.assertEqual(code, 1, k)
            self.assertIn("アソシエイトの表示がない", out, k)

    def test_note_body_pr_and_assoc_ok(self):
        for k, body in self.BODIES.items():
            code, out = self.note_body(self.PR + "\n" + body + "\n" + self.ASSOC)
            self.assertEqual(code, 0, f"{k}\n{out}")

    def test_note_body_neither_ok(self):
        for k, body in self.BODIES.items():
            code, out = self.note_body(body)
            self.assertEqual(code, 0, f"{k}\n{out}")

    def test_note_body_link_without_pr_ng(self):
        # 逆の場合（Amazon のリンクがあるのに PR 表記がない）は前から拾えている
        link = "https://www.amazon.co.jp/dp/4087211649?tag=eurogridnote-22"
        for k, body in self.BODIES.items():
            code, out = self.note_body(body + "\n" + link + "\n" + self.ASSOC)
            self.assertEqual(code, 1, k)
            self.assertIn("冒頭のPR表記がない", out, k)

    def test_note_body_link_and_pr_without_assoc_once(self):
        # リンクありで表示なしのとき、NG の行は前と同じ1行だけ（重ねて出さない）
        code, out = self.note_body(self.PR + "\nhttps://www.amazon.co.jp/dp/4087211649?tag=eurogridnote-22\n")
        self.assertEqual(code, 1)
        self.assertEqual(out.count("アソシエイトの表示がない"), 1, out)


def folder(post=None, x=None):
    d = tempfile.TemporaryDirectory()
    if post is not None:
        pathlib.Path(d.name, "post.json").write_text(json.dumps(post, ensure_ascii=False))
    if x is not None:
        pathlib.Path(d.name, "x.json").write_text(json.dumps(x, ensure_ascii=False))
    return d


TH = {"platform": "threads", "publish_at": "2026-11-13T12:08:00+09:00", "text": "本文",
      "topic_tag": "MotoGP", "reply": "出典\nMotosan https://www.motosan.es/a"}
XJ = {"text": "本文", "reply": "出典：\nMotosan https://www.motosan.es/a"}


class Folder(unittest.TestCase):
    def check(self, post=None, x=None):
        d = folder(post, x)
        try:
            return run("folder", d.name)
        finally:
            d.cleanup()

    def test_ok(self):
        code, out = self.check(TH, XJ)
        self.assertEqual(code, 0, out)
        self.assertIn("x.json reply", out)

    def test_x_json_only(self):
        self.assertEqual(self.check(x=XJ)[0], 0)

    def test_replies_chain_checked(self):
        post = dict(TH, replies=["ひとつ目", "#だめ"])
        code, out = self.check(post)
        self.assertEqual(code, 1)
        self.assertIn("replies[2]", out)

    def test_round_minute(self):
        self.assertEqual(self.check(dict(TH, publish_at="2026-11-13T12:15:00+09:00"))[0], 1)

    def test_topic_tag(self):
        self.assertEqual(self.check(dict(TH, topic_tag="F1"))[0], 1)

    def test_x_json_url_in_reply_ok(self):
        self.assertEqual(self.check(x=dict(XJ, reply="出典：\nMotosan https://www.motosan.es/a"))[0], 0)

    def test_x_json_old_names_only_reply_ng(self):
        self.assertEqual(self.check(x=dict(XJ, reply="出典：Motosan（11/9）。URLはThreadsの同じ投稿の返信に"))[0], 1)

    def test_x_json_extra_key(self):
        self.assertEqual(self.check(x=dict(XJ, image="a.png"))[0], 1)

    def test_x_json_after_posting(self):
        ok = dict(XJ, status_ids=["1", "2"], posted_at="2026-11-13T12:20:00+09:00")
        self.assertEqual(self.check(x=ok)[0], 0)
        self.assertEqual(self.check(x=dict(XJ, status_ids=["1"]))[0], 1)

    def test_x_json_without_reply(self):
        self.assertEqual(self.check(x={"text": "本文"})[0], 1)

    # 24時間以内の返信2つは replies に出た順で（2026-12-03 ユーロ決定）
    def test_x_json_replies_ok(self):
        x = {"text": "本文", "replies": ["⚠️ネタバレ：結果\n\n中身", "出典：\nMotosan https://www.motosan.es/a"]}
        code, out = self.check(x=x)
        self.assertEqual(code, 0, out)
        self.assertIn("x.json replies[1]", out)
        self.assertIn("x.json replies[2]", out)

    def test_x_json_replies_first_not_spoiler_ng(self):
        x = {"text": "本文", "replies": ["結果\n\n中身", "出典：\nMotosan https://www.motosan.es/a"]}
        code, out = self.check(x=x)
        self.assertEqual(code, 1)
        self.assertIn("ネタバレ", out)

    def test_x_json_replies_last_not_source_ng(self):
        for last in ("出典：Motosan（11/9）。URLはThreadsの同じ投稿の返信に", "出典：\nCrash.net https://www.crash.net/a",
                     "出典：\nMotosan https://www.motosan.es/a（12/1）"):
            x = {"text": "本文", "replies": ["⚠️ネタバレ：結果", last]}
            self.assertEqual(self.check(x=x)[0], 1, last)

    def test_x_json_replies_first_too_long_ng(self):
        x = {"text": "本文", "replies": ["⚠️ネタバレ：" + "あ" * 140, "出典：\nMotosan https://www.motosan.es/a"]}
        self.assertEqual(self.check(x=x)[0], 1)

    def test_x_json_replies_empty_item_ng(self):
        self.assertEqual(self.check(x={"text": "本文", "replies": ["⚠️ネタバレ：結果", ""]})[0], 1)

    def test_x_json_replies_not_list_ng(self):
        self.assertEqual(self.check(x={"text": "本文", "replies": "⚠️ネタバレ：結果"})[0], 1)

    def test_x_json_reply_and_replies_together_ng(self):
        x = {"text": "本文", "reply": "出典：\nMotosan https://www.motosan.es/a",
             "replies": ["⚠️ネタバレ：結果", "出典：\nMotosan https://www.motosan.es/a"]}
        code, out = self.check(x=x)
        self.assertEqual(code, 1)
        self.assertIn("一緒", out)

    def test_x_json_replies_only_one_ng(self):
        code, out = self.check(x={"text": "本文", "replies": ["⚠️ネタバレ：結果"]})
        self.assertEqual(code, 1)
        self.assertIn("2つ以上", out)

    def test_x_json_replies_three_ok(self):
        x = {"text": "本文", "replies": ["⚠️ネタバレ：結果", "出典：\nMotosan https://www.motosan.es/a",
                                       "出典：\nOA Sport https://www.oasport.it/b"]}
        code, out = self.check(x=x)
        self.assertEqual(code, 0, out)
        self.assertIn("x.json replies[3]", out)

    def test_x_json_replies_middle_not_source_ng(self):
        x = {"text": "本文", "replies": ["⚠️ネタバレ：結果", "出典：Motosan（11/9）",
                                       "出典：\nOA Sport https://www.oasport.it/b"]}
        code, out = self.check(x=x)
        self.assertEqual(code, 1)
        self.assertIn("replies[2]", out)

    def test_x_json_replies_second_without_head_ng(self):
        x = {"text": "本文", "replies": ["⚠️ネタバレ：結果", "Motosan https://www.motosan.es/a"]}
        code, out = self.check(x=x)
        self.assertEqual(code, 1)
        self.assertIn("「出典：」で始まっていない", out)

    def test_x_json_note_posted_by_ok(self):
        x = dict(XJ, status_ids=["1", "2"], posted_at="2026-12-02T07:54:00+09:00", posted_by="euro", note="記録メモ")
        self.assertEqual(self.check(x=x)[0], 0)

    def test_publish_at_null(self):
        self.assertEqual(self.check(dict(TH, publish_at=None))[0], 0)

    def test_empty_reply_in_chain_is_ng(self):
        self.assertEqual(self.check(dict(TH, replies=[""]))[0], 1)

    def test_topic_tag_missing_ok(self):
        post = dict(TH); post.pop("topic_tag")
        self.assertEqual(self.check(post)[0], 0)

    def test_story(self):
        self.assertEqual(self.check({"publish_at": "2026-11-13T19:22:00+09:00", "story": True})[0], 0)

    def test_x_json_too_long(self):
        self.assertEqual(self.check(x=dict(XJ, text="あ" * 141))[0], 1)

    def test_instagram(self):
        ig = {"publish_at": "2026-11-13T19:22:00+09:00", "caption": "本文 #a #b #c"}
        self.assertEqual(self.check(ig)[0], 0)

    def test_unknown_post_kind(self):
        self.assertEqual(self.check({"publish_at": "2026-11-13T19:22:00+09:00"})[0], 1)


class RealPosts(unittest.TestCase):
    """2026-12-01 の決定（X の出典の URL を返信に直接書く）以降に出した投稿が folder で通ること。
    12/2 の2本は 2026-12-03 のユーロ決定で replies 形式に直した。"""

    def test_published_after_rule(self):
        root = SCRIPT.parent.parent / "posts"
        for name in ("2026-12-02-th-marquez-final-run", "2026-12-02-th-bagnaia-aprilia-first-day"):
            d = root / name
            self.assertTrue((d / "x.json").exists(), name)
            x = json.loads((d / "x.json").read_text(encoding="utf-8"))
            self.assertNotIn("reply", x, name)
            self.assertEqual(len(x["replies"]) + 1, len(x["status_ids"]), name)
            code, out = run("folder", str(d))
            self.assertEqual(code, 0, f"{name}\n{out}")


if __name__ == "__main__":
    unittest.main()
