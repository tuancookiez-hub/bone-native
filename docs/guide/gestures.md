# Gestures

A gesture belongs to the box in which you call it.

## Dragging

```blood
v.col("card", bone.Style { width: 160.0, height: 160.0, radius: 24.0, background: RED, move_x: s.x + s.by_x }) { mut v =>
    v.on_drag { d => .Dragged(d) }
}
```

```blood
.Dragged(d) => {
    // It follows the finger, and stays where it was let go.
    if d.stage is .End { s.x += d.dx }
    s.by_x = if d.stage is .Move { d.dx } else { 0.0 }
}
```

`d` has `dx` and `dy` since the beginning, `x` and `y` in the box, `speed_x` and `speed_y`, and the `width` and `height` of the box. A drag ends with `.End`, or with `.Cancel` when something else took the finger.

On a page that scrolls, a sideways drag is yours and an upright one scrolls. `v.on_drag_with(bone.DragOptions { .. })` changes that: `firm: true` wins over the page, `hold: true` begins only after a moment, and `way` takes one direction only.

## Swiping

```blood
v.col("photo", bone.Style { flex: 1.0 }) { mut v =>
    v.on_swipe(.Left, .Next)
    v.on_swipe(.Down, .Close)
}
```

`v.on_swipe_any` hears all four directions in one message.

## Two taps

```blood
v.col("card", bone.Style { padding: 16.0, radius: 12.0, press_opacity: if v.env.platform is .Ios { 0.6 } else { bone.UNSET } }) { mut v =>
    v.on_press(.Next)
    v.on_double_press(.Louder)
    v.on_long_press(.Delete)
    v.ripple(bone.CLEAR)
    v.text("name", "Photo", bone.Style {})
}
```

All three kinds of presses live side by side. A single tap on such a view is told about a quarter of a second later, because only then it is known to be single, so do not use it on buttons that must be quick. Not everybody can tap twice:
offer the same with a button or with `v.action`.

## Android's ripple

`v.ripple` in a box that can be pressed lets a wave run from the finger, as in Android's own apps. `bone.CLEAR` stands for a light shade of the ink. An iPhone has no such thing and shows `press_opacity` instead.

## Two fingers

```blood
v.col("map", bone.Style { flex: 1.0, scale: s.level }) { mut v =>
    v.on_pinch { p => .Pinched(p) }
}
```

`p.scale` is 2 when the fingers are twice as far apart as at the beginning, and `p.turn` is in degrees.

Not everybody can drag or pinch. Give a button for the same thing too. Rows that are swiped aside or put in order are ready made: see [Lists](lists.md).

## Letting fingers through

A picture over a button takes its touches. With `v.touches(.Through)` in the picture's box, it and all that is in it let them through. `v.touches(.Inside)` does so only for the box itself, and what is in it can still be pressed:

```blood
v.col("over", bone.Style { position: .Absolute, left: 0.0, right: 0.0, top: 0.0, bottom: 0.0, justify: .End }) { mut v =>
    v.touches(.Inside)
    v.button("new", "New letter", .Save, bone.Style { padding: 16.0, background: RED, color: bone.WHITE })
}
```

## Zoom

```blood
v.zoom("photo", bone.ZoomOptions { most: 4.0, aspect: 1.5 }, bone.Style { flex: 1.0 }) { mut v =>
    v.image("it", s.url, .Contain, bone.Style { flex: 1.0 })
}
```

Two fingers make the content larger and smaller, one finger moves it while it is large, and a double tap makes it 2.5 times as large (`double`) or as it was. `least` and `most` are the limits. `aspect` is the width of the picture divided by its height, so that nobody can move into the empty stripes beside it. `cmds.zoom_to("page/photo", 1.0)` sets it back.

Inside [`v.pages`](lists.md#pages-that-are-swiped) a finger turns the page as long as there is nothing more to see on that side.

## Drawing with a finger or a pencil

`v.on_pen` hears everything that a finger or a pencil does on a view, from the first touch on. The page around it holds still meanwhile. It belongs on a canvas (see [Pictures](pictures.md)):

```blood
v.sketch_with("paper", "Paper to draw on", bone.Style { height: 160.0 }, { mut c =>
    for i in 0..s.lines.len() { c.stroke(bone.soft_trace(s.lines[i]), BLUE, bone.SketchLine { width: s.wide[i] }) }
}, { mut v => v.on_pen(bone.PenOptions {}) { p => .Drew(p.stage, p.kind, p.points.clone()) } })
```

- `p.kind` tells a `.Finger`, a `.Pencil`, its `.Eraser` (Android) and a `.Mouse` apart.
- `p.points` may hold several points, because a pencil is read more often than the screen is drawn. Each has its place, `pressure`, `tilt` and `angle`.
- With `bone.PenOptions { pencil_only: true }` only the pencil draws, and fingers scroll the page.

## Mouse and trackpad

A press works with a mouse as with a finger, lists scroll with the wheel, and a right click opens the menu of `v.hold_menu`. For more there are two calls on the open view:

```blood
v.on_hover { h => .Over(h.on) }
v.on_wheel { w => .Rolled(w.dy) }
```

iOS tells of hovering on an iPad only. For right clicks and the wheel on an iPad put `<key>UIApplicationSupportsIndirectInputEvents</key><true/>` into Info.plist.

## A keyboard with real keys

```blood
v.shortcut("cmd+s", "Save", .Save)
v.shortcut("escape", "Close", .Close)
v.key_moves(bone.KeyMark { color: BLUE })
```

`v.shortcut` sends its message as long as `draw` calls it. `cmd` is Ctrl on Android. While the person types in a field, only keys with `cmd`, `ctrl` or `alt` count. The iPad shows the titles

On Android the first shortcut after a field with an open keyboard has gone is lost now and then, about one in twenty on an emulator with Android 15. A plain Kotlin app loses it as well.
while Command is held down.

`v.key_moves` lets Tab and the arrows go from one thing to the next on the iPhone and the iPad, with a mark around it, and Return presses it. Android does this in every app by itself and has a mark
of its own.

In your tests: `t.keys("cmd+s")`, `t.pen("page/paper", .Pencil, points)` and `t.hover("page/box", true)`.
