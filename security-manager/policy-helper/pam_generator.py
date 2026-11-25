#!/usr/bin/python3
"""Declarative PAM stack generator, validator, and INI merger for Security Manager."""

from pathlib import Path
import re

PAM_FPRINTD_MODULE = "pam_fprintd.so"
PAM_HOWDY_MODULE = "/usr/lib/security/howdy/pam_howdy.so"
PAM_BIOMETRIC_ROUTE = "/usr/local/libexec/pam-biometric-route"

SERVICES = ("sddm", "kde", "sudo", "sudo-i", "polkit-1")
INTERACTIVE_SERVICES = ("sddm", "kde", "sudo", "sudo-i", "polkit-1")

HOWDY_CONFIG_PATH = Path("/etc/howdy/config.ini")
SDDM_THEME_CONF_USER = Path("/usr/share/sddm/themes/WhiteSur-dark/theme.conf.user")
KSCREENLOCKER_XDG_RC = Path("/etc/xdg/kscreenlockerrc")

_SDDM_HEADER = """#%PAM-1.0

# Block login if they are globally disabled
auth    requisite       pam_nologin.so
auth    required        pam_succeed_if.so user != root quiet_success
"""

_SDDM_FOOTER = """# gnome_keyring breaks QProcess
-auth   optional        pam_gnome_keyring.so
-auth   optional        pam_kwallet5.so

@include common-account

# SELinux needs to be the first session rule.  This ensures that any
# lingering context has been cleared.  Without this it is possible that a
# module could execute code in the wrong domain.
session [success=ok ignore=ignore module_unknown=ignore default=bad] pam_selinux.so close
# Create a new session keyring.
session optional        pam_keyinit.so force revoke
session required        pam_limits.so
session required        pam_loginuid.so
@include common-session
# SELinux needs to intervene at login time to ensure that the process starts
# in the proper default security context.  Only sessions which are intended
# to run in the user's context should be run after this.
session [success=ok ignore=ignore module_unknown=ignore default=bad] pam_selinux.so open
-session optional       pam_gnome_keyring.so auto_start
-session optional       pam_kwallet5.so auto_start

@include common-password

# From the pam_env man page
# Since setting of PAM environment variables can have side effects to other modules, this module should be the last one on the stack.

# Load environment from /etc/environment
session required        pam_env.so

# Load environment from /etc/default/locale and ~/.pam_environment
session required        pam_env.so envfile=/etc/default/locale user_readenv=1
"""

_SUDO_HEADER = """#%PAM-1.0

# Set up user limits from /etc/security/limits.conf.
session    required   pam_limits.so

session    required   pam_env.so readenv=1 user_readenv=0
session    required   pam_env.so readenv=1 envfile=/etc/default/locale user_readenv=0
"""


def _build_routed_auth_lines(fingerprint: bool, face: bool, sddm_mode: bool) -> list[str]:
    """Build auth lines for SDDM or KDE lockscreen with exact algorithmic jump offsets."""
    biometrics = []
    if fingerprint:
        biometrics.append(f"{PAM_FPRINTD_MODULE} max-tries=4 timeout=10")
    if face:
        biometrics.append(PAM_HOWDY_MODULE)

    # Number of rules between pam_unix and pam_permit:
    # - non-biometric fast-fail (if any biometric enabled)
    # - face router (only if both fingerprint and face enabled)
    # - active biometric modules
    # - pam_deny.so
    if not biometrics:
        if sddm_mode:
            return [
                "auth    [success=1 default=ignore] pam_unix.so nullok try_first_pass",
                "auth    requisite       pam_deny.so",
                "auth    required        pam_permit.so",
            ]
        return [
            "auth    sufficient                      pam_unix.so nullok try_first_pass",
            "auth    requisite                       pam_deny.so",
            "auth    required                        pam_permit.so",
        ]

    has_face_router = fingerprint and face
    if fingerprint and face:
        non_bio_mode = "non-biometric"
    elif fingerprint:
        non_bio_mode = "empty-only"
    else:
        non_bio_mode = "face-only"

    # Count lines after pam_unix up to and including pam_deny.so
    # lines_after_unix = 1 (non-biometric) + (1 if has_face_router else 0) + len(biometrics) + 1 (pam_deny)
    lines_to_deny = (1 if has_face_router else 0) + len(biometrics)
    lines_to_permit = 1 + lines_to_deny + 1

    lines = []
    if sddm_mode:
        lines.append(f"auth    [success={lines_to_permit} default=ignore] pam_unix.so nullok try_first_pass")
        lines.append(
            f"auth    [success={lines_to_deny} default=ignore] pam_exec.so quiet expose_authtok "
            f"{PAM_BIOMETRIC_ROUTE} {non_bio_mode}"
        )
        if has_face_router:
            lines.append(
                f"auth    [success=1 default=ignore] pam_exec.so quiet expose_authtok "
                f"{PAM_BIOMETRIC_ROUTE} face"
            )
        for idx, mod in enumerate(biometrics):
            skip_to_permit = len(biometrics) - idx
            lines.append(f"auth    [success={skip_to_permit} default=ignore] {mod}")
        lines.append("auth    requisite       pam_deny.so")
        lines.append("auth    required        pam_permit.so")
    else:
        lines.append("auth    sufficient                      pam_unix.so nullok try_first_pass")
        lines.append(
            f"auth    [success={lines_to_deny} default=ignore]      pam_exec.so quiet expose_authtok "
            f"{PAM_BIOMETRIC_ROUTE} {non_bio_mode}"
        )
        if has_face_router:
            lines.append(
                f"auth    [success=1 default=ignore]      pam_exec.so quiet expose_authtok "
                f"{PAM_BIOMETRIC_ROUTE} face"
            )
        for idx, mod in enumerate(biometrics):
            if idx == len(biometrics) - 1:
                lines.append(f"auth    [success=done default=ignore]   {mod}")
            else:
                lines.append(f"auth    sufficient                      {mod}")
        lines.append("auth    requisite                       pam_deny.so")
        lines.append("auth    required                        pam_permit.so")
    return lines


def generate_pam(service: str, fingerprint: bool, face: bool) -> str:
    """Generate a validated PAM configuration string for the given service."""
    if service not in SERVICES:
        raise ValueError(f"Unsupported PAM service: {service}")

    if service == "sddm":
        auth_block = "\n".join(_build_routed_auth_lines(fingerprint, face, sddm_mode=True))
        return f"{_SDDM_HEADER}\n{auth_block}\n{_SDDM_FOOTER}"

    if service == "kde":
        auth_block = "\n".join(_build_routed_auth_lines(fingerprint, face, sddm_mode=False))
        return (
            "#%PAM-1.0\n\n"
            "# PAM configuration for KDE screen locker (kscreenlocker)\n"
            f"{auth_block}\n\n"
            "@include common-account\n"
            "@include common-password\n"
            "@include common-session\n"
        )

    if service in ("sudo", "sudo-i"):
        session_include = "@include common-session-noninteractive" if service == "sudo" else "@include common-session"
        biometric_lines = []
        active_mods = []
        if fingerprint:
            active_mods.append(f"auth sufficient {PAM_FPRINTD_MODULE} max-tries=3 timeout=10")
        if face:
            active_mods.append(f"auth sufficient {PAM_HOWDY_MODULE}")
        if active_mods:
            biometric_lines.append(
                f"auth [success=ignore default={len(active_mods)}] pam_succeed_if.so quiet uid >= 1000"
            )
            biometric_lines.extend(active_mods)
        bio_block = ("\n" + "\n".join(biometric_lines) + "\n") if biometric_lines else "\n"
        return (
            f"{_SUDO_HEADER}{bio_block}\n"
            "@include common-auth\n"
            "@include common-account\n"
            f"{session_include}\n"
        )

    # polkit-1: never uses __BIOMETRIC_FACE__ routing; always keeps @include common-auth
    polkit_lines = ["#%PAM-1.0", ""]
    active_mods = []
    if fingerprint:
        active_mods.append(f"auth sufficient {PAM_FPRINTD_MODULE} max-tries=3 timeout=10")
    if face:
        active_mods.append(f"auth sufficient {PAM_HOWDY_MODULE}")
    if active_mods:
        polkit_lines.append(
            f"auth [success=ignore default={len(active_mods)}] pam_succeed_if.so quiet uid >= 1000"
        )
        polkit_lines.extend(active_mods)
    polkit_lines.extend([
        "@include common-auth",
        "@include common-account",
        "@include common-password",
        "@include common-session",
        "",
    ])
    return "\n".join(polkit_lines)


def validate_pam_stack(service: str, content: str) -> list[str]:
    """Validate PAM invariants and jump bounds. Returns a list of error strings (empty = valid)."""
    errors = []
    if service not in SERVICES:
        return [f"Unknown service: {service}"]

    if service in ("sddm", "kde"):
        if "pam_unix.so" not in content:
            errors.append(f"{service}: missing mandatory pam_unix.so password fallback")
    elif service in ("sudo", "sudo-i", "polkit-1"):
        if "@include common-auth" not in content and "pam_unix.so" not in content:
            errors.append(f"{service}: missing mandatory @include common-auth password fallback")

    if service == "polkit-1" and "__BIOMETRIC_FACE__" in content:
        errors.append("polkit-1: must not use __BIOMETRIC_FACE__ token routing")

    # Parse auth rules (count @include common-auth as an auth rule target)
    auth_rules = []
    for raw in content.splitlines():
        stripped = raw.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if stripped == "@include common-auth":
            auth_rules.append(stripped)
            continue
        if stripped.startswith("@"):
            continue
        if stripped.startswith("auth") or stripped.startswith("-auth"):
            auth_rules.append(stripped)

    total = len(auth_rules)
    seen_password_auth = False
    for idx, rule in enumerate(auth_rules):
        if "pam_unix.so" in rule or rule == "@include common-auth":
            seen_password_auth = True
        elif "pam_permit.so" in rule and not seen_password_auth:
            errors.append(f"{service}: pam_permit.so appears before password fallback at auth rule #{idx}")
        for match in re.finditer(r"\b(?:success|default)=(\d+)\b", rule):
            jump = int(match.group(1))
            target = idx + 1 + jump
            if target >= total:
                errors.append(
                    f"{service}: jump {match.group(0)} at auth rule #{idx} lands out of bounds ({target} >= {total})"
                )
    return errors


def parse_pam_policy(content: str) -> dict:
    """Inspect PAM file text to determine whether fingerprint, face, and password are enabled."""
    lines = [
        line.strip()
        for line in content.splitlines()
        if line.strip() and not line.strip().startswith("#")
    ]
    joined = "\n".join(lines)
    return {
        "password": ("pam_unix.so" in joined) or ("@include common-auth" in joined),
        "fingerprint": PAM_FPRINTD_MODULE in joined,
        "face": PAM_HOWDY_MODULE in joined,
    }


def read_howdy_flags(path: Path = HOWDY_CONFIG_PATH) -> dict:
    """Read disabled and disabled-login flags from Howdy config.ini if readable."""
    result = {"exists": path.exists(), "disabled": False, "disabled_login": False}
    if not path.is_file():
        return result
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return result
    for line in text.splitlines():
        stripped = line.split("#", 1)[0].split(";", 1)[0].strip()
        if "=" not in stripped:
            continue
        k, v = [part.strip().lower() for part in stripped.split("=", 1)]
        if k == "disabled":
            result["disabled"] = v in ("true", "1", "yes")
        elif k == "disabled-login":
            result["disabled_login"] = v in ("true", "1", "yes")
    return result


def read_current_policies() -> dict:
    """Read live PAM & Howdy policy state without requiring root privileges."""
    services = {}
    for svc in SERVICES:
        pam_path = Path("/etc/pam.d") / svc
        fallback_path = Path("/usr/lib/pam.d") / svc
        target = pam_path if pam_path.is_file() else fallback_path
        if target.is_file():
            try:
                services[svc] = parse_pam_policy(target.read_text(encoding="utf-8", errors="replace"))
                services[svc]["source"] = str(target)
            except OSError:
                services[svc] = {"password": True, "fingerprint": False, "face": False, "source": "unreadable"}
        else:
            services[svc] = {"password": True, "fingerprint": False, "face": False, "source": "missing"}

    return {
        "services": services,
        "howdy": read_howdy_flags(),
        "modules": {
            "fprintd": any(
                Path(p).is_file()
                for p in (
                    "/usr/lib/x86_64-linux-gnu/security/pam_fprintd.so",
                    "/lib/x86_64-linux-gnu/security/pam_fprintd.so",
                    "/usr/lib/security/pam_fprintd.so",
                )
            ),
            "howdy": Path(PAM_HOWDY_MODULE).is_file(),
            "route": Path(PAM_BIOMETRIC_ROUTE).is_file(),
        },
    }


def merge_ini_file(existing_text: str, section: str, updates: dict) -> str:
    """Merge key=value updates into a specific INI section while preserving existing keys."""
    lines = existing_text.splitlines()
    out = []
    in_section = False
    section_found = False
    written_keys = set()
    section_header = f"[{section}]"

    def flush_missing():
        for k, v in updates.items():
            if k not in written_keys:
                out.append(f"{k}={v}")
                written_keys.add(k)

    for line in lines:
        stripped = line.strip()
        if stripped.startswith("[") and stripped.endswith("]"):
            if in_section:
                flush_missing()
            in_section = (stripped == section_header)
            if in_section:
                section_found = True
            out.append(line)
            continue

        if in_section and "=" in stripped and not stripped.startswith(("#", ";")):
            key = stripped.split("=", 1)[0].strip()
            if key in updates:
                out.append(f"{key}={updates[key]}")
                written_keys.add(key)
                continue
        out.append(line)

    if in_section:
        flush_missing()
    elif not section_found:
        if out and out[-1].strip():
            out.append("")
        out.append(section_header)
        flush_missing()

    return "\n".join(out) + "\n"
