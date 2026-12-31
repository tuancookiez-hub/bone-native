# Layout

A screen is boxes in boxes. `v.col` puts what is in it below each other, `v.row` beside each other.

```blood
v.col("card", bone.Style { padding: 20.0, gap: 12.0, radius: 16.0, background: v.ink().fade(0.06) }) { mut v =>
    v.row("top", bone.Style { justify: .Between, align: .Center }) { mut v =>
        v.text("name", "Harbour walk", bone.HEADING)
        v.text("long", "4 km", bone.CAPTION)
    }
    v.text("about", "Flat, with a view of the sea.", bone.BODY)
}
```

| In `bone.Style` | It does |
|---|---|
| `flex: 1.0` | takes the room that is left, shared with others that have it |
| `width`, `height`, `min_width`, `max_height` ... | a size in points. `width_pct: 50.0` is half of the box around it |
| `padding`, `padding_x`, `padding_top` ... | space inside |
| `margin`, `margin_y`, `margin_left` ... | space outside |
| `gap` | space between the things in a box |
| `justify` | where things stand along the box: `.Start`, `.Center`, `.End`, `.Between`, `.Around`, `.Evenly` |
| `align` | and across it: `.Start`, `.Center`, `.End`, `.Stretch`, `.Baseline` |
| `wrap: true` | goes on in the next line when a row is full |
| `position: .Absolute` | stands on its own, at `left`, `top`, `right`, `bottom` of the box around it |

A style can begin with another one: `bone.Style { color: RED, ..card }` is `card` with red letters.

## Around the clock and the keyboard

The page has the whole screen, also under the clock and the line at the bottom. `v.env` says how much of that to leave free:

```blood
let page = bone.Style {
    flex: 1.0, background: v.paper()
    padding_top: v.env.top, padding_bottom: v.env.bottom + v.env.keyboard
}
v.col("page", page) { mut v => v.text("hello", "Hello", bone.TITLE) }
```

`v.env` also has `width`, `height`, `left`, `right`, `dark`, `font_scale`, `reduce_motion` and `platform`. When the phone is turned, the keyboard comes or the person changes to dark, `draw` runs again.

## Pages that scroll

```blood
v.scroll("page", bone.Style { flex: 1.0, padding: 20.0, gap: 12.0 }) { mut v =>
    for i in 0u32..30u32 { v.text("line$i", "Line $i", bone.BODY) }
}
v.strip("days", bone.Style { height: 60.0, gap: 8.0 }, bone.ScrollOptions { bars: false }) { mut v =>
    for i in 1u32..15u32 { v.text("day$i", "$i", bone.HEADING) }
}
```

`strip` scrolls sideways. With `bone.ScrollOptions { snap: 90.0 }` it stops at every 90 points. For many rows take a [list](lists.md).

## An empty box

`v.space("line", bone.Style { height: 1.0, background: GREY })` draws a line, a dot or a colored field. With `flex: 1.0` it pushes what comes after it to the end.

## From the right

For Arabic or Hebrew, begin `draw` with `v.rtl(v.env.rtl)`. Rows and texts then run from the right. `padding_start` and `margin_end` turn with them, `padding_left` does not. A `strip` begins at its right end, while `v.pages` and sideways lists still begin at the left.

## Blur behind a view

```blood
v.row("bar", bone.Style { position: .Absolute, left: 0.0, right: 0.0, bottom: 0.0, height: 80.0, background: bone.WHITE.fade(0.4) }) { mut v =>
    v.blur_behind(.Normal, bone.WHITE.fade(0.92))
    v.text("name", "Letters", bone.Style {})
}
```

What lies behind the bar shines through softly. There is `.Thin`, `.Normal` and `.Thick`. The view's own background goes above the blur, so give it a see-through color or none. Android can blur from version 12 on; before that the
view gets the plain color in the second place, which should be nearly solid. On Android the blur follows whenever the page changes or scrolls, but not a film or a map that plays behind it. On an iPhone, people who asked for less
transparency see a solid bar.

## Gradients, shadows, dashes, turning

These hang on the box in which you call them:

```blood
v.col("sun", bone.Style { height: 120.0, radius: 16.0, border_width: 2.0, border_color: bone.BLACK }) { mut v =>
    v.gradient(.Round(0.5, 0.3, 140.0), [(bone.rgb(0xFFE29A), 0.0), (bone.rgb(0xF2784B), 0.6), (bone.rgb(0x7A2E5D), 1.0)])
    v.shadows([bone.BoxShadow { y: 2.0, blur: 4.0 }, bone.BoxShadow { y: 16.0, blur: 32.0 }, bone.BoxShadow { y: 2.0, blur: 6.0, inside: true }])
    v.dashed(.Dashed)
    v.turned(bone.Turn { x: 20.0, at_y: 1.0 })
}
```

- `v.gradient` takes as many colors as you like, each with its place from 0 to 1. `.Line(180.0)` runs down and `.Line(90.0)` to the right; `.Round(x, y, far)` begins at a point, in parts of the box, and ends `far` points away from it.
  Android knows eight directions, and before version 10 it spreads the colors evenly.
- `v.shadows` takes the place of `shadow_color`. A shadow can be moved, blurred, made larger with `spread`, or lie `inside`. Shadows want one `radius` for all corners, and a box with `overflow: .Hidden` cuts off those around it.
- `v.dashed` makes dashes or dots of the border that the style asks for. Dots are round on an iPhone and square on Android.
- `v.turned` turns a box in depth, in degrees, and slants it. `at_x` and `at_y` say around which point, also for `rotate` and `scale`: 0.5 is the middle. Before version 10 Android does not slant.

## Fading out and mixing

```blood
v.col("end", bone.Style { height: 60.0, background: bone.BLACK }) { mut v =>
    v.mask(180.0, [(bone.BLACK, 0.0), (bone.CLEAR, 1.0)])
    v.mixed(.Multiply)
}
```

`v.mask` shows a box and all in it only as far as the colors are solid, so this one fades out downwards. Android does it from version 12 on and shows the whole box before that. `v.mixed` mixes the box with what lies behind it in the same
box: `.Multiply`, `.Screen`, `.Overlay`, `.Darken` or `.Lighten`, on Android from version 10 on.
