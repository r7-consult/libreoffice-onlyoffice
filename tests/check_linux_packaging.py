import os
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
PACK = (ROOT / "scripts/pack.sh").read_text(); INSTALL = (ROOT / "scripts/install-linux.sh").read_text(); UNINSTALL = (ROOT / "scripts/uninstall-linux.sh").read_text()
for marker in ("set -eu", "bin/pluginhost.so", "UPDATED_SUPPORTED_PLATFORM", "linux_x86_64", "pluginhost.so", "zip"): assert marker in PACK, marker
for marker in ("--profile", "--oxt", "PLUGINHOST_TEST_UNOPKG", "LIBREOFFICE", "add --force", " list", "--version"): assert marker in INSTALL, marker
assert "--shared" not in INSTALL
for marker in ("--profile", "PLUGINHOST_TEST_UNOPKG", "UNOPKG", "remove org.example.pluginhost"): assert marker in UNINSTALL, marker
assert "--shared" not in UNINSTALL


def check_launcher():
    with TemporaryDirectory() as temp_dir:
        temp = Path(temp_dir).resolve()
        runtime = temp / "runtime"
        runtime.mkdir(mode=0o700)
        plugins = temp / "custom plugins"
        plugins.mkdir()
        oxt = temp / "fake.oxt"
        oxt.touch()
        trace = temp / "calls"
        profile = "profile %41 # café"
        profile_arg = f"-env:UserInstallation={temp.as_uri()}/profile%20%2541%20%23%20caf%C3%A9"

        soffice = temp / "soffice"
        soffice.write_text(r'''#!/bin/sh
if [ "$1" = --version ]; then
    printf '%s\n' version >> "$PH_TEST_TRACE"
    printf 'LibreOffice %s\n' "$PH_TEST_LO_VERSION"
else
    printf '%s\n' soffice "$PLUGINHOST_PLUGINS_DIR" "xauthority:${XAUTHORITY+x}" "$@" >> "$PH_TEST_TRACE"
fi
''')
        soffice.chmod(0o700)
        unopkg = temp / "unopkg"
        unopkg.write_text(r'''#!/bin/sh
printf 'unopkg %s\n%s\n' "$2" "$1" >> "$PH_TEST_TRACE"
''')
        unopkg.chmod(0o700)

        env = {
            "PATH": f"{temp}:{os.defpath}",
            "LO_PROGRAM": str(temp),
            "PH_OXT": str(oxt),
            "PH_PROFILE_DIR": profile,
            "PH_TEST_TRACE": str(trace),
            "PH_TEST_LO_VERSION": "7.5.3.2 9f56dff12ba03b9acd7730a5a481eea045e468f3",
            "PLUGINHOST_PLUGINS_DIR": str(plugins),
            "XDG_RUNTIME_DIR": str(runtime),
        }
        def run(script, *args, **overrides):
            trace.write_text("")
            result = subprocess.run(
                [str(ROOT / script), *args],
                cwd=temp,
                env={**env, **overrides},
                capture_output=True, text=True, timeout=10,
            )
            return result, trace.read_text().splitlines()

        for older in ("7.4", "7.5.2.9", "7.5.3.1"):
            result, calls = run("run-calc.sh", PH_TEST_LO_VERSION=older)
            assert result.returncode != 0 and f"{older} is too old" in result.stderr, result
            assert calls == ["version"], calls

        launch = ["soffice", str(plugins), "xauthority:", profile_arg, "--calc",
                  "--norestore", "--nolockcheck", "--nofirststartwizard"]
        install = ["unopkg add", profile_arg, "unopkg list", profile_arg]
        result, calls = run("run-calc.sh")
        assert result.returncode == 0, result
        assert calls == ["version", *install, *launch], calls
        assert (temp / profile).is_dir()

        result, calls = run("scripts/install-linux.sh", "--profile", profile, "--oxt", str(oxt))
        assert result.returncode == 0, result
        assert calls == ["version", *install], calls

        result, calls = run("scripts/uninstall-linux.sh", "--profile", profile)
        assert result.returncode == 0, result
        assert calls == ["unopkg remove", profile_arg], calls

        failing_python = temp / "python3"
        failing_python.write_text("#!/bin/sh\nexit 67\n")
        failing_python.chmod(0o700)
        for script, args in (
            ("run-calc.sh", ()),
            ("scripts/install-linux.sh", ("--profile", profile, "--oxt", str(oxt))),
            ("scripts/uninstall-linux.sh", ("--profile", profile)),
        ):
            result, calls = run(script, *args)
            assert result.returncode == 67, result
            assert not calls, calls
        failing_python.unlink()

        oxt.unlink()
        result, calls = run("run-calc.sh")
        assert result.returncode != 0 and "package not found" in result.stderr, result
        assert not calls, calls

        unopkg.unlink()
        result, calls = run("run-calc.sh", PH_INSTALL="0")
        assert result.returncode == 0, result
        assert calls == launch, calls


def check_pack_preserves_previous_archive():
    with TemporaryDirectory() as work:
        temp = Path(work).resolve()
        library = temp / "pluginhost.so"
        subprocess.run(["cc", "-x", "c", "-shared", "-Wl,-rpath,/build/sdk",
                        "-o", str(library), "-"], input="", text=True, check=True)
        output = temp / "pluginhost-linux_x86_64.oxt"
        output.write_bytes(b"previous archive")
        def pack(**paths):
            return subprocess.run(
                ["bash", str(ROOT / "scripts/pack.sh")],
                env={**os.environ, "PATH": f"{temp}:{os.environ['PATH']}",
                     "PH_BUILD_DIR": str(temp / "build"), "PH_LIB": str(library),
                     "PH_DIST_DIR": str(temp), "PH_PLATFORM": "linux_x86_64", **paths},
                cwd=temp,
                capture_output=True, text=True, timeout=15,
            )

        result = pack()
        assert result.returncode != 0 and "ELF RPATH or RUNPATH" in result.stderr, result
        assert output.read_bytes() == b"previous archive"

        object_file = temp / "pluginhost.o"
        subprocess.run(["cc", "-x", "c", "-c", "-o", str(object_file), "-"],
                       input="int pluginhost_fixture;", text=True, check=True)
        object_file.replace(library)
        result = pack()
        assert result.returncode != 0 and "no ELF dynamic table" in result.stderr, result
        assert output.read_bytes() == b"previous archive"

        subprocess.run(["cc", "-x", "c", "-shared", "-o", str(library), "-"],
                       input="", text=True, check=True)
        zip_tool = temp / "zip"
        zip_tool.write_text('#!/bin/sh\nprintf partial > "$2"\nexit 23\n')
        zip_tool.chmod(0o700)
        assert pack().returncode == 23
        assert output.read_bytes() == b"previous archive"
        assert not list(temp.glob(".pack.*"))
        zip_tool.unlink()
        result = pack()
        assert result.returncode == 0, result
        subprocess.run(["unzip", "-tq", str(output)], check=True, capture_output=True)

        result = pack(PH_BUILD_DIR="build with spaces", PH_DIST_DIR="dist with spaces")
        assert result.returncode == 0, result
        relative_output = temp / "dist with spaces" / output.name
        subprocess.run(["unzip", "-tq", str(relative_output)], check=True, capture_output=True)


check_launcher()
check_pack_preserves_previous_archive()
print("check_linux_packaging: PASS")
