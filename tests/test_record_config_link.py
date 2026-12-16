"""`record init` and `record extend` keep a configuration kept as a link, and its mode."""

from test_record_in_force import Case


class Link(Case):
    def linked(self):
        kept = self.root / "dotfiles" / "config.toml"
        kept.parent.mkdir()
        kept.write_text("", encoding="utf-8")
        kept.chmod(0o640)
        (self.home / "config.toml").symlink_to(kept)
        return kept

    def test_record_init_keeps_the_link_and_writes_its_target(self):
        kept = self.linked()
        code, out = self.run_cli(
            "record",
            "init",
            "--body",
            str(self.body),
            "--scope",
            str(self.inside),
            "--until",
            "2099-12-31",
        )
        self.assertEqual(code, 0, out)
        self.assertTrue((self.home / "config.toml").is_symlink())
        self.assertIn("[[record]]", kept.read_text(encoding="utf-8"))
        self.assertEqual(kept.stat().st_mode & 0o7777, 0o640)

    def test_record_extend_keeps_the_link_and_writes_its_target(self):
        kept = self.linked()
        self.run_cli(
            "record",
            "init",
            "--body",
            str(self.body),
            "--scope",
            str(self.inside),
            "--until",
            "2099-12-31",
        )
        code, out = self.run_cli("record", "extend", "--name", "record", "--until", "2100-01-31")
        self.assertEqual(code, 0, out)
        self.assertTrue((self.home / "config.toml").is_symlink())
        self.assertIn("2100-01-31", kept.read_text(encoding="utf-8"))

    def test_a_new_configuration_is_private_to_its_owner(self):
        code, out = self.run_cli(
            "record",
            "init",
            "--body",
            str(self.body),
            "--scope",
            str(self.inside),
            "--until",
            "2099-12-31",
        )
        self.assertEqual(code, 0, out)
        self.assertEqual((self.home / "config.toml").stat().st_mode & 0o7777, 0o600)
