"""Tests for deny_scan.py (written before it). Run: python -m unittest discover -s scripts -p "test_*.py"."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import deny_scan as ds  # noqa: E402  (fails until the script exists: expected first run)


class DenyScanTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def write(self, rel, text):
        p = self.root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(text.encode("utf-8"))

    def hits(self, terms=()):
        return [(h.path, h.rule) for h in ds.scan(self.root, terms)]

    def test_clean_tree_has_no_hits(self):
        self.write("a.md", "Plain text with https://example.org/x and noreply@example.com and the word desk-sk-free.\n")
        self.assertEqual(self.hits(), [])

    def test_generic_shapes_are_caught(self):
        cases = {"email.md": "write to jane.doe@" + "company.io today",
                 "aws.md": "key AKIA" + "ABCDEFGHIJKLMNOP",
                 "openai.md": "sk-" + "a" * 24,
                 "gh.md": "ghp_" + "b" * 36,
                 "pem.md": "-----BEGIN RSA " + "PRIVATE KEY-----",
                 "win.md": "C:\\" + "Users\\jdoe\\notes.md",
                 "posix.md": "/" + "home/jdoe/notes.md",
                 "mac.md": "/" + "Users/jdoe/notes.md"}
        for name, text in cases.items():
            self.write(name, text + "\n")
        found = {path for path, _ in self.hits()}
        self.assertEqual(found, set(cases))

    def test_private_terms_are_whole_word_and_case_sensitive(self):
        self.write("a.md", "Acme ran it.\n")
        self.write("b.md", "Acmeville and acme are different words.\n")
        self.assertEqual(self.hits(["Acme"]), [("a.md", "term")])

    def test_terms_file_lines_and_comments(self):
        f = self.root.parent / (self.root.name + "-terms.txt")
        f.write_text("# private list\nAcme\n\n  Zed  \n", encoding="utf-8")
        try:
            self.assertEqual(ds.load_terms(f), ["Acme", "Zed"])
        finally:
            f.unlink()

    def test_binary_git_and_skipped_folders_ignored(self):
        self.write(".git/config", "jane.doe@" + "company.io\n")
        self.write("tools/__pycache__/x.pyc", "jane.doe@" + "company.io\n")
        (self.root / "img.png").write_bytes(b"\x89PNG\x00jane.doe@" + b"company.io")
        self.assertEqual(self.hits(), [])

    def test_report_never_prints_the_term(self):
        self.write("a.md", "Acme ran it.\n")
        text = ds.render(ds.scan(self.root, ["Acme"]))
        self.assertIn("a.md:1", text)
        self.assertNotIn("Acme", text)

    def test_image_names_and_git_remotes_are_not_emails(self):
        self.write("a.md", "logo@2x.png and git@" + "github.com:owner/repo.git and git@" + "gitlab.com:o/r.git\n")
        self.assertEqual(self.hits(), [])

    def test_only_the_co_author_trailer_address_is_allowed_at_its_domain(self):
        self.write("ok.md", "Co-Authored-By: Claude <noreply@" + "anthropic.com>\n")
        self.write("other.md", "write to jane.doe@" + "anthropic.com today\n")
        self.write("prefix.md", "x.noreply@" + "anthropic.com\n")
        self.write("suffix.md", "noreply@" + "anthropic.com.evil.io\n")
        self.write("bang.md", "ops!noreply@" + "anthropic.com\n")
        self.write("quote.md", "a'noreply@" + "anthropic.com\n")
        self.assertEqual(sorted(self.hits()), [("bang.md", "email"), ("other.md", "email"), ("prefix.md", "email"),
                                               ("quote.md", "email"), ("suffix.md", "email")])

    def test_bad_terms_file_and_help_exit_codes(self):
        import contextlib
        import io
        with contextlib.redirect_stderr(io.StringIO()), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(ds.main([str(self.root), "--terms", str(self.root / "missing.txt")]), 2)
            (self.root.parent / (self.root.name + "-bad.txt")).write_bytes(b"caf\xe9\n")
            try:
                self.assertEqual(ds.main([str(self.root), "--terms",
                                          str(self.root.parent / (self.root.name + "-bad.txt"))]), 2)
            finally:
                (self.root.parent / (self.root.name + "-bad.txt")).unlink()
            self.assertEqual(ds.main(["--help"]), 0)

    def test_hashed_terms_match_whole_tokens_any_case(self):
        import hashlib
        digest = hashlib.sha256(b"zorblax9").hexdigest()
        self.write("url.md", "see https://github.com/ZorbLax9/repo\n")
        self.write("plain.md", "zorblax9 was here\n")
        self.write("longer.md", "zorblax99 and xzorblax9 are other words\n")
        found = sorted((h.path, h.rule) for h in ds.scan(self.root, hashed=[digest]))
        self.assertEqual(found, [("plain.md", "hashed-term"), ("url.md", "hashed-term")])

    def test_hashed_term_report_never_prints_the_term(self):
        import hashlib
        self.write("a.md", "zorblax9\n")
        text = ds.render(ds.scan(self.root, hashed=[hashlib.sha256(b"zorblax9").hexdigest()]))
        self.assertIn("a.md:1  hashed-term", text)
        self.assertNotIn("zorblax9", text.lower())

    def test_hashed_terms_with_hyphen_or_underscore_match(self):
        import hashlib
        self.write("a.md", "see github.com/Old-Account/x\n")
        self.write("b.md", "user old_account here\n")
        self.write("c.md", "old account and old-accounts are other words\n")
        hashed = [hashlib.sha256(b"old-account").hexdigest(), hashlib.sha256(b"old_account").hexdigest()]
        found = sorted((h.path, h.rule) for h in ds.scan(self.root, hashed=hashed))
        self.assertEqual(found, [("a.md", "hashed-term"), ("b.md", "hashed-term")])

    def test_shipped_hashed_terms_are_sha256_hex(self):
        self.assertIsInstance(ds.HASHED_TERMS, tuple)              # empty as shipped; any entry must be a hash
        for h in ds.HASHED_TERMS:
            self.assertRegex(h, r"^[0-9a-f]{64}$")

    def test_shipped_hashed_terms_apply_by_default(self):
        import hashlib
        old = ds.HASHED_TERMS
        ds.HASHED_TERMS = (hashlib.sha256(b"zorblax9").hexdigest(),)
        try:
            self.write("a.md", "github.com/zorblax9/x\n")
            self.assertEqual(self.hits(), [("a.md", "hashed-term")])
        finally:
            ds.HASHED_TERMS = old

    def test_main_exit_codes(self):
        self.assertEqual(ds.main([str(self.root)]), 0)
        self.write("a.md", "jane.doe@" + "company.io\n")
        self.assertEqual(ds.main([str(self.root)]), 1)


if __name__ == "__main__":
    unittest.main()
