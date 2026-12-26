"""Writes the names that Blood may call into the two package files, from the code itself, and chooses the app
that is built: python tools/names.py [examples/rain]

The app may be in a folder of its own, anywhere. Blood wants everything it builds inside one folder, so such an app is copied
to build/app first."""
import pathlib, plistlib, re, shutil, sys

root = pathlib.Path(__file__).resolve().parent.parent
source = pathlib.Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else root / "examples/rain"
if not (source / "package.blood").is_file():
    sys.exit(f"{source} has no package.blood")
if source.is_relative_to(root):
    app = source.relative_to(root).as_posix()
else:
    app = "build/app"
    shutil.rmtree(root / app, ignore_errors=True)
    shutil.copytree(source, root / app, ignore=shutil.ignore_patterns(".*", "build"))
    # Wherever the app says bone is, from here it is two folders up.
    package = root / app / "package.blood"
    text = re.sub(r'(name: "bone", source: \.Path \{ path: ")[^"]*', r"\1../../bone", package.read_text("utf-8"))
    package.write_bytes(text.encode())


def write(path, text):
    # Bytes, so that Windows does not change the ends of the lines.
    (root / path).write_bytes(text.encode())


def names(folder):
    text = "\n".join(p.read_text("utf-8") for p in sorted((root / folder).glob("*.blood")) if p.name != "package.blood")
    found = re.findall(r'@objc\("([^"]+)"\)', text)
    found += re.findall(r'^\s*fn .*= "([^"]+)";', text, re.M)
    found += re.findall(r'@c_symbol\("([^"]+)"\)', text)
    found += re.findall(r'@export\("([^"]+)"\)', text)
    if "@indirect" in text:
        found.append("@indirect")
    return sorted(set(found))


def ffi(folder):
    lines = "".join(f'            "{n}"\n' for n in names(folder))
    return f"    ffi: Ffi {{\n        symbols: [\n{lines}        ]\n    }}\n"



def parts():
    """Which of the larger parts the app uses: those of which it calls something, or that its Info.plist asks for. The others stay out."""
    keys = {"pick": ["BoneCamera"], "frame": ["BoneVideo", "BoneWeb", "BoneMaps"], "person": ["BoneLocation", "BoneFace", "BoneDomain", "CFBundleURLTypes"],
            "shop": ["BoneShop", "BonePush"]}
    info = plistlib.loads((source / "Info.plist").read_bytes()) if (source / "Info.plist").is_file() else {}
    # The app's own code, and that of packages beside it which it names.
    folders, code = [source], ""
    for folder in folders:
        for file in sorted(folder.rglob("*.blood")):
            text = file.read_text("utf-8")
            code += text + "\n"
            if file.name == "package.blood":
                folders += [f for p in re.findall(r'\.Path \{ path: "([^"]+)"', text) if (f := (file.parent / p).resolve()) != root / "bone" and f.is_dir() and f not in folders]
    out = ["/// Which of the larger parts this app uses. Written by tools/names.py.", "namespace bone", ""]
    for part, wants in keys.items():
        offers = "\n".join(p.read_text("utf-8") for p in [root / f"bone/{part}.blood"])
        calls = re.findall(r"^pub fn (?:View|Cmds)\.(\w+)", offers, re.M)
        others = re.findall(r"^pub (?:fn|struct|enum) (\w+)\b(?!\.)", offers, re.M)
        used = any(info.get(k) for k in wants) or re.search(r"\.(?:" + "|".join(calls) + r")\b", code) or re.search(r"\bbone\.(?:" + "|".join(others) + r")\b", code)
        out.append(f"pub const HAS_{part.upper()}: bool = {'true' if used else 'false'}")
    # Looks of texts are fields of a style, and small sounds a single call.
    for name, sign in (("LOOKS", r"\b(?:color_to|outline|glow):"), ("BLIP", r"\.blip\(")):
        out.append(f"pub const HAS_{name}: bool = " + ("true" if re.search(sign, code) else "false"))
    write("bone/parts.blood", "\n".join(out) + "\n")


parts()
write("bone/package.blood", 
    'Package {\n    name: "bone"\n    version: "0.1.0"\n' + ffi("bone") + "}\n")
write("workspace.blood", f'Workspace {{ members: ["bone", "entry", "droid", "{app}"] }}\n')
# One front door for each phone.
for door in ("entry", "droid"):
    write(f"{door}/package.blood",
        'Package {\n    name: "' + door + '"\n    version: "0.1.0"\n    deps: [\n'
        '        Dep { name: "bone", source: .Path { path: "../bone" }, allow_ffi: true }\n'
        '        Dep { name: "app", source: .Path { path: "../' + app + '" }, allow_ffi: true, caps: [.Fs] }\n    ]\n' + ffi(door) + "}\n")
print(len(names("bone")), "names for bone")
