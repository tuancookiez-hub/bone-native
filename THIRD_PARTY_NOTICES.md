# Third-party notices

## blood-native

https://github.com/erkamyaman/blood-native

Most of `bone/` began as its `blood/native` folder: the views, styles, springs, messages, the search for changes and the test tools.
Changed since: the name of the package, a slider, sound commands, pages and sheets. New are `layout`, `args`, `sound`, the iPhone side (`kit`, `host`,
`work`, `start`, `entry/`) and the Android side (`java`, `dex`, the files that begin with `droid`, `droid/`).

```text
MIT License

Copyright (c) 2026 Erkam Yaman

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

## Fonts and drawing code in `docs/art`

- `blood.blood` and `make_assets.py` come from [bloodyframes](https://github.com/tuancookiez-hub/bloodyframes), by the same author, who gives them under the MIT licence here.
- `anton.blood` holds shapes of Anton, and `media/OpenMono-SemiBold.ttf` is a part of OpenMono. Both are under the SIL Open Font License 1.1:
  see `Anton-OFL.txt` and `media/OpenMono-OFL.txt`.

## Fonts in `site`

`anton.woff2` and `openmono.woff2` are the Latin letters of the two fonts above, for the web site, under the same licence. `name.webp` and `skull.png` are cut out of `docs/assets/banner.png`.

## Font in `examples/ink`

`Anton-Regular.ttf` is Anton, under the SIL Open Font License 1.1: see `examples/ink/assets/fonts/Anton-OFL.txt`.

## Fonts of the preview in the browser

They are in `tools/live/fonts` and in no app. `inter.woff2` is Inter 4.1, Copyright 2016 The Inter Project Authors, changed by `fit.py` so that its letters are as wide as those of the iPhone. `roboto.woff2` and `roboto-italic.woff2` are Roboto 3.016, Copyright 2011 The Roboto Project Authors, with fewer letters. Both are under the SIL Open Font License 1.1: see `inter-license.txt` and `roboto-license.txt` there.

## wasm3

Only apps that take updates (`v.updates`) contain [wasm3](https://github.com/wasm3/wasm3). It is not in this repository: `tools/ota/fetch.py` fetches it.

```
MIT License

Copyright (c) 2019 Steven Massey, Volodymyr Shymanskyy

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```
