#!/usr/bin/python3
"""Unit tests for Security Manager PAM generator, validator, and INI merger."""

from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "policy-helper"))
import pam_generator as pg  # noqa: E402


class PamGeneratorTests(unittest.TestCase):
    def test_all_services_and_combinations_valid(self):
        for svc in pg.SERVICES:
            for fp in (False, True):
                for face in (False, True):
                    with self.subTest(service=svc, fp=fp, face=face):
                        text = pg.generate_pam(svc, fingerprint=fp, face=face)
                        errors = pg.validate_pam_stack(svc, text)
                        self.assertEqual(errors, [])
                        parsed = pg.parse_pam_policy(text)
                        self.assertTrue(parsed["password"])
                        self.assertEqual(parsed["fingerprint"], fp)
                        self.assertEqual(parsed["face"], face)

    def test_polkit_never_uses_biometric_face_token(self):
        text = pg.generate_pam("polkit-1", fingerprint=True, face=True)
        self.assertNotIn("__BIOMETRIC_FACE__", text)
        self.assertIn("@include common-auth", text)

    def test_sudo_uses_uid_1000_not_hardcoded_username(self):
        for svc in ("sudo", "sudo-i"):
            text = pg.generate_pam(svc, fingerprint=True, face=False)
            self.assertIn("uid >= 1000", text)
            self.assertNotIn("user = sfg14", text)

    def test_sddm_jump_math_matches_exact_rule_indices(self):
        text = pg.generate_pam("sddm", fingerprint=True, face=True)
        self.assertIn("[success=5 default=ignore] pam_unix.so", text)
        self.assertIn("[success=3 default=ignore] pam_exec.so quiet expose_authtok /usr/local/libexec/pam-biometric-route non-biometric", text)
        self.assertIn("[success=1 default=ignore] pam_exec.so quiet expose_authtok /usr/local/libexec/pam-biometric-route face", text)
        self.assertIn("[success=2 default=ignore] pam_fprintd.so", text)
        self.assertIn("[success=1 default=ignore] /usr/lib/security/howdy/pam_howdy.so", text)
        self.assertIn("pam_gnome_keyring.so", text)
        self.assertIn("pam_kwallet5.so", text)

    def test_validator_rejects_missing_password_fallback(self):
        errors = pg.validate_pam_stack("kde", "auth sufficient pam_fprintd.so\n")
        self.assertTrue(any("pam_unix.so" in e for e in errors))

    def test_validator_rejects_out_of_bounds_jump(self):
        bad = (
            "auth [success=99 default=ignore] pam_unix.so\n"
            "auth requisite pam_deny.so\n"
            "auth required pam_permit.so\n"
        )
        errors = pg.validate_pam_stack("sddm", bad)
        self.assertTrue(any("out of bounds" in e for e in errors))

    def test_validator_rejects_pam_permit_before_password_auth(self):
        bad = (
            "auth sufficient pam_permit.so\n"
            "auth [success=1 default=ignore] pam_unix.so\n"
            "auth requisite pam_deny.so\n"
            "auth required pam_permit.so\n"
        )
        errors = pg.validate_pam_stack("sddm", bad)
        self.assertTrue(any("pam_permit.so" in e for e in errors))

    def test_single_sensor_routing_modes(self):
        fp_only = pg.generate_pam("sddm", fingerprint=True, face=False)
        self.assertIn("pam-biometric-route empty-only", fp_only)
        self.assertNotIn("pam-biometric-route face", fp_only)

        face_only = pg.generate_pam("kde", fingerprint=False, face=True)
        self.assertIn("pam-biometric-route face-only", face_only)
        self.assertNotIn("pam_fprintd.so", face_only)

    def test_merge_ini_updates_howdy_core_section(self):
        existing = "[core]\ndisabled = true\n\n[debug]\nend_report = false\n"
        merged = pg.merge_ini_file(existing, "core", {"disabled": "false", "disabled-login": "false"})
        core_part = merged.split("[debug]")[0]
        self.assertIn("disabled=false", core_part)
        self.assertIn("disabled-login=false", core_part)

    def test_merge_ini_preserves_existing_keys(self):
        existing = "[General]\nbackground=background.jpeg\ntype=image\n"
        merged = pg.merge_ini_file(
            existing,
            "General",
            {"TouchIdEnabled": "true", "FaceIdEnabled": "false"},
        )
        self.assertIn("background=background.jpeg", merged)
        self.assertIn("type=image", merged)
        self.assertIn("TouchIdEnabled=true", merged)
        self.assertIn("FaceIdEnabled=false", merged)

    def test_read_current_policies_returns_expected_structure(self):
        pol = pg.read_current_policies()
        self.assertIn("services", pol)
        self.assertIn("howdy", pol)
        self.assertIn("modules", pol)
        for svc in pg.SERVICES:
            self.assertIn(svc, pol["services"])
            self.assertTrue(pol["services"][svc]["password"])


if __name__ == "__main__":
    unittest.main()
