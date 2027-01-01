"""Unit tests for GanttPath™ 1.3 built-in JSON localization (i18n)."""

from __future__ import annotations

import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from ganttcraft.cli import run_cli, should_run_cli
from ganttcraft.core.i18n import (
    SUPPORTED_LANGUAGES,
    available_languages,
    bundled_locales_dir,
    detect_system_language,
    install_language_pack,
    normalize_lang_code,
    set_language,
    t,
)
from ganttcraft.io.config_store import AppConfig, load_config, save_config


class TestI18nCatalogsAndLoader(unittest.TestCase):
    def tearDown(self) -> None:
        set_language("en")

    def test_all_eight_builtin_catalogs_exist_and_match_english_keys(self) -> None:
        expected_codes = {"en", "de", "es", "zh_CN", "ja", "pt_BR", "fr", "ko"}
        actual_codes = {code for code, _, _ in SUPPORTED_LANGUAGES}
        self.assertEqual(actual_codes, expected_codes)

        loc_dir = bundled_locales_dir()
        en_data = json.loads((loc_dir / "en.json").read_text(encoding="utf-8"))
        en_keys = set(en_data.keys())
        self.assertGreater(len(en_keys), 100)

        for code in sorted(expected_codes):
            path = loc_dir / f"{code}.json"
            self.assertTrue(path.is_file(), f"Missing catalog: {path}")
            data = json.loads(path.read_text(encoding="utf-8"))
            missing = en_keys - set(data.keys())
            self.assertEqual(missing, set(), f"{code}.json missing keys: {sorted(missing)}")

    def test_normalize_and_system_detection(self) -> None:
        self.assertEqual(normalize_lang_code("de_DE.UTF-8"), "de")
        self.assertEqual(normalize_lang_code("es-MX"), "es")
        self.assertEqual(normalize_lang_code("zh-Hans"), "zh_CN")
        self.assertEqual(normalize_lang_code("zh_CN.UTF-8"), "zh_CN")
        self.assertEqual(normalize_lang_code("ja_JP.UTF-8"), "ja")
        self.assertEqual(normalize_lang_code("pt-BR"), "pt_BR")
        self.assertEqual(normalize_lang_code("pt_PT"), "pt_BR")
        self.assertEqual(normalize_lang_code("fr_FR.UTF-8"), "fr")
        self.assertEqual(normalize_lang_code("ko_KR.UTF-8"), "ko")
        self.assertEqual(normalize_lang_code("xx_YY"), "en")

        with mock.patch.dict(os.environ, {"GANTTPATH_LANG": "ja_JP.UTF-8"}, clear=False):
            self.assertEqual(detect_system_language(), "ja")

    def test_translations_and_english_fallback(self) -> None:
        set_language("es")
        self.assertEqual(t("tab.project"), "Proyecto")
        self.assertEqual(t("nonexistent.key", "Fallback"), "Fallback")

        set_language("de")
        self.assertEqual(t("cmd.custom_fields"), "Benutzerdef. Felder")

        set_language("zh_CN")
        self.assertEqual(t("tab.task"), "任务")

        set_language("ja")
        self.assertEqual(t("tab.help"), "ヘルプ")

        set_language("pt_BR")
        self.assertEqual(t("tab.project"), "Projeto")

        set_language("fr")
        self.assertEqual(t("ribbon.file"), "Fichier")

        set_language("ko")
        self.assertEqual(t("tab.view"), "보기")

    def test_config_round_trip_language(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg_path = Path(tmp) / "config.json"
            cfg = AppConfig(language="de")
            save_config(cfg, cfg_path)
            loaded = load_config(cfg_path)
            self.assertEqual(loaded.language, "de")

    def test_user_pack_install_and_override(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            pack_src = Path(tmp) / "it.json"
            pack_src.write_text(
                json.dumps(
                    {
                        "meta.code": "it",
                        "meta.native_name": "Italiano",
                        "meta.english_name": "Italian",
                        "tab.project": "Progetto",
                    }
                ),
                encoding="utf-8",
            )
            with mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": tmp}, clear=False):
                code, dest = install_language_pack(pack_src)
                self.assertEqual(code, "it")
                self.assertTrue(dest.is_file())
                codes = {e["code"] for e in available_languages()}
                self.assertIn("it", codes)
                set_language("it")
                self.assertEqual(t("tab.project"), "Progetto")
                # Missing keys fall back to English cleanly
                self.assertEqual(t("tab.help"), "Help")

    def test_cli_lang_flag_and_subcommands(self) -> None:
        self.assertTrue(should_run_cli(["--lang", "es", "info", "plan.xml"]))
        self.assertTrue(should_run_cli(["--lang=de", "check", "plan.xml"]))
        self.assertTrue(should_run_cli(["lang", "list"]))
        self.assertFalse(should_run_cli(["--lang", "fr"]))

        sample = Path(__file__).resolve().parent.parent / "samples" / "sample_schedule.xml"
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": tmp}, clear=False):
                out = io.StringIO()
                err = io.StringIO()
                rc = run_cli(["--lang", "es", "info", str(sample)], stdout=out, stderr=err)
                self.assertEqual(rc, 0)
                self.assertIn("Proyecto:", out.getvalue())

                # JSON keys must remain English regardless of language
                out_j = io.StringIO()
                rc_j = run_cli(["--lang", "ja", "info", str(sample), "--json"], stdout=out_j, stderr=err)
                self.assertEqual(rc_j, 0)
                payload = json.loads(out_j.getvalue())
                self.assertIn("tasks_total", payload)
                self.assertIn("critical_task_ids", payload)

                # lang set persists default language
                out_set = io.StringIO()
                rc_set = run_cli(["lang", "set", "ko"], stdout=out_set, stderr=err)
                self.assertEqual(rc_set, 0)
                self.assertEqual(load_config().language, "ko")

                # lang list --json returns all 8 built-in languages
                out_list = io.StringIO()
                rc_list = run_cli(["lang", "list", "--json"], stdout=out_list, stderr=err)
                self.assertEqual(rc_list, 0)
                list_data = json.loads(out_list.getvalue())
                self.assertEqual(list_data["active"], "ko")
                self.assertGreaterEqual(len(list_data["languages"]), 8)


if __name__ == "__main__":
    unittest.main()
