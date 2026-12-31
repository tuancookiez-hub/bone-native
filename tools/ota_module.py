"""Makes the inside of an update: python3 tools/ota_module.py examples/hello -o hello.wasm

The result is the app's own code with the part of the framework that draws, as WebAssembly without a single import. Its last line of output is the
fingerprint: only an app that was built with the same one can run it (`ota_fingerprint`). An app without updates has none, so for tests there is --any.

The framework is copied to build/ota first, so nothing here changes. Needs Blood with its wasm-ld, on any computer."""
import argparse, os, pathlib, re, shutil, subprocess, sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import doctor

root = pathlib.Path(__file__).resolve().parent.parent
MODULE = '''/// The inside of an update, made by tools/ota_module.py. See bone/ota_module.blood.
namespace ota_module

struct Held { it: bone.OtaModule<app.State, app.Msg> }

/// The app from its beginning. The answer is what the other two want first.
@export("bone_ota_open")
pub fn open() -> u64 { std.hot.box_new<Held>(Held { it: bone.OtaModule.new<app.State, app.Msg>(app.State {}) }) }

/// One call. The answer waits: so many words.
@export("bone_ota_call")
pub fn call(held: u64, input: [u8]) -> u32 {
    std.hot.with_box_mut<Held, u32>(held) { mut h =>
        h.it.call(input, app.draw, app.on)
        h.it.answer.len().to_u32()
    }
}

@export("bone_ota_take")
pub fn take(held: u64, mut out: [u32]) { std.hot.with_box<Held, ()>(held) { h => for i in 0..out.len { out[i] = h.it.answer[i] } } }
'''


def beside(app):
    """The app and the packages in this folder that it names."""
    found = [app]
    for folder in found:
        text = (folder / "package.blood").read_text("utf-8") if (folder / "package.blood").is_file() else ""
        for path in re.findall(r'\.Path \{ path: "([^"]+)"', text):
            other = (folder / path).resolve()
            if other != root / "bone" and other.is_relative_to(root) and other.is_dir() and other not in found:
                found.append(other)
    return found


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("app")
    parser.add_argument("-o", dest="out", required=True)
    parser.add_argument("--any", action="store_true", help="also an app that takes no updates, for tests")
    parser.add_argument("--parts", help="for Bone Player: a parts.blood whose parts it gets in the place of its own")
    args = parser.parse_args()
    app, out = pathlib.Path(args.app).resolve(), pathlib.Path(args.out).resolve()
    if not (app / "package.blood").is_file():
        sys.exit(f"{app} has no package.blood")
    tree = root / "build/ota/tree"
    shutil.rmtree(tree, ignore_errors=True)
    skip = shutil.ignore_patterns(".*", "build", "__pycache__")
    shutil.copytree(root / "bone", tree / "bone", ignore=shutil.ignore_patterns("*_tests.blood", "ota"))
    shutil.copytree(root / "tools", tree / "tools", ignore=skip)
    for door in ("entry", "droid", "ota_module"):
        (tree / door).mkdir()
    source = app
    if app.is_relative_to(root):
        for folder in beside(app):
            shutil.copytree(folder, tree / folder.relative_to(root), ignore=skip, dirs_exist_ok=True)
        source = tree / app.relative_to(root)
    env = dict(os.environ, BONE_OTA_INSIDE="1", BLOOD_CPU="-mno-simd128")
    if sys.platform == "darwin" and "BLOOD_CC" not in env:
        # Apple's clang cannot make WebAssembly, Homebrew's can.
        brew = doctor.mac_wasm()
        if not brew:
            sys.exit("Apple's compiler cannot build updates. This one can, and is free: brew install llvm lld")
        env.update(brew)
    if subprocess.run([sys.executable, tree / "tools/names.py", source], env=env, stdout=subprocess.DEVNULL).returncode:
        # It has said why.
        sys.exit(1)
    if args.parts:
        # The player and the app speak in words that depend on the parts, so both must have the same ones. Which it wants itself, for tools/play.py.
        file, book = tree / "bone/parts.blood", tree / "bone/wordbook.blood"
        shutil.copy(file, tree / "own_parts.blood")
        file.write_bytes(pathlib.Path(args.parts).read_bytes().replace(b"OTA_INSIDE: bool = false", b"OTA_INSIDE: bool = true"))
        book.write_bytes(book.read_bytes().replace(b"HAS_WORDS: bool = false", b"HAS_WORDS: bool = true"))
    parts = (tree / "bone/parts.blood").read_text("utf-8")
    mark = re.search(r'OTA_MARK: str = "([^"]*)"', parts)[1]
    if not mark and not args.any:
        sys.exit("This app takes no updates: it has no BoneUpdateURL and BoneUpdateKey in Info.plist. See docs.")
    space = (tree / "workspace.blood").read_text("utf-8")
    place = re.search(r'"([^"]+)"\] \}', space)[1]
    # The add-ons too, because the app calls their functions. What they do on the phone stays in the compiled app.
    kits = "".join(f'"{name}", ' for name in re.findall(r'"(build/addons/[^"]+)"', space))
    (tree / "workspace.blood").write_bytes(f'Workspace {{ members: ["bone", {kits}"{place}", "ota_module"] }}\n'.encode())
    (tree / "ota_module/ota_module.blood").write_bytes(MODULE.encode())
    (tree / "ota_module/package.blood").write_bytes(('Package {\n    name: "ota_module"\n    version: "0.1.0"\n    deps: [\n'
        '        Dep { name: "bone", source: .Path { path: "../bone" }, allow_ffi: true }\n'
        f'        Dep {{ name: "app", source: .Path {{ path: "../{place}" }}, allow_ffi: true, caps: [.Fs] }}\n    ]\n'
        '    ffi: Ffi { symbols: ["bone_ota_open", "bone_ota_call", "bone_ota_take"] }\n}\n').encode())
    blood = ["blood"]
    if os.name == "nt" and (root / "b.ps1").is_file():
        # This computer's own way to its tools.
        shutil.copy(root / "b.ps1", tree)
        blood = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(tree / "b.ps1")]
    made = tree / "out.wasm"
    for words in (["pkg", "lock"], ["build", "ota_module", "--target", "wasm32-unknown-unknown", "--emit", "cdylib", "--release", f"--opt={os.environ.get('BONE_OPT', '2')}", "-o", "out.wasm"]):
        done = subprocess.run(blood + words, cwd=tree, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
        if done.returncode:
            sys.exit(f"blood {' '.join(words)} failed:\n{done.stdout}")
    out.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy(made, out)
    print(f"{out}: {out.stat().st_size} bytes")
    print(mark)


if __name__ == "__main__":
    main()
