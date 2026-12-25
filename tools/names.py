"""Writes the names that Blood may call into the two package files, from the code itself, and chooses the app
that is built: python tools/names.py [examples/rain]

The app may be in a folder of its own, anywhere. Blood wants everything it builds inside one folder, so such an app is copied
to build/app first."""
import pathlib, re, shutil, sys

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
