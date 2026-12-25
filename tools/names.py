"""Writes the names that Blood may call into the two package files, from the code itself, and chooses the app
that is built: python tools/names.py [examples/rain]"""
import pathlib, re, sys

root = pathlib.Path(__file__).resolve().parent.parent
app = sys.argv[1] if len(sys.argv) > 1 else "examples/rain"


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
