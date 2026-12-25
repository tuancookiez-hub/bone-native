package app.tuandev.ktrain

import android.animation.ValueAnimator
import android.app.Activity
import android.content.res.ColorStateList
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.os.Bundle
import android.view.Gravity
import android.view.MotionEvent
import android.view.View
import android.view.animation.OvershootInterpolator
import android.widget.FrameLayout
import android.widget.LinearLayout
import android.widget.SeekBar
import android.widget.Space
import android.widget.TextView

private const val NIGHT = 0xFF0B1020.toInt()
private const val DEEP = 0xFF1B2B55.toInt()
private const val SKY = 0xFF6C9BFF.toInt()
private const val MIST = 0xFF9DB0D8.toInt()

fun weather(a: Float) = when { a < 0.2f -> "a drizzle"; a < 0.45f -> "light rain"; a < 0.7f -> "steady rain"; a < 0.9f -> "heavy rain"; else -> "a storm" }

/** The rain screen with the views that Android itself has, no libraries. */
class Rain : Activity() {
    private var playing = false
    private var amount = 0.45f
    private var minutes = 0
    private var size = 168f
    private var glow = 0f
    private var move: ValueAnimator? = null
    private lateinit var words: TextView
    private lateinit var ring: View
    private lateinit var button: TextView
    private val chips = mutableListOf<TextView>()
    private val timeUp = Runnable { playing = false; minutes = 0; show() }

    private fun dp(v: Float) = (v * resources.displayMetrics.density + 0.5f).toInt()
    private fun round(color: Int, radius: Float) = GradientDrawable().apply { setColor(color); cornerRadius = dp(radius).toFloat() }
    private fun text(words: String, size: Float, color: Int, weight: Int) = TextView(this).apply {
        text = words; textSize = size; setTextColor(color); typeface = Typeface.create(Typeface.DEFAULT, weight, false); gravity = Gravity.CENTER
    }

    private fun plan() {
        button.removeCallbacks(timeUp)
        if (playing && minutes > 0) button.postDelayed(timeUp, minutes * 60_000L)
    }

    private fun show() {
        words.text = weather(amount)
        button.text = if (playing) "Pause" else "Play"
        for ((i, m) in TIMES.withIndex()) {
            chips[i].background = round(if (m == minutes) Color.WHITE else 0x1FFFFFFF, 18f)
            chips[i].setTextColor(if (m == minutes) NIGHT else MIST)
        }
        val size0 = size; val glow0 = glow
        val size1 = if (playing) 200 + 70 * amount else 168f
        val glow1 = if (playing) 0.35f else 0f
        if (size0 == size1 && glow0 == glow1) return
        move?.cancel()
        move = ValueAnimator.ofFloat(0f, 1f).apply {
            duration = 400
            interpolator = OvershootInterpolator()
            addUpdateListener {
                val t = it.animatedValue as Float
                size = size0 + (size1 - size0) * t
                glow = glow0 + (glow1 - glow0) * t
                ring.scaleX = size / 270; ring.scaleY = size / 270
                ring.alpha = glow.coerceIn(0f, 1f)
            }
            start()
        }
    }

    override fun onCreate(saved: Bundle?) {
        super.onCreate(saved)
        val page = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            clipChildren = false
            background = GradientDrawable(GradientDrawable.Orientation.TOP_BOTTOM, intArrayOf(NIGHT, DEEP))
            setPadding(dp(32f), dp(134f), dp(32f), dp(66f))
        }
        val wide = LinearLayout.LayoutParams.MATCH_PARENT
        val fit = LinearLayout.LayoutParams.WRAP_CONTENT
        fun gap() = page.addView(Space(this), LinearLayout.LayoutParams(wide, 0, 1f))

        page.addView(text("Rain", 54f, Color.WHITE, 700), LinearLayout.LayoutParams(wide, fit))
        words = text("", 19f, MIST, 400)
        page.addView(words, LinearLayout.LayoutParams(wide, fit).apply { topMargin = dp(8f) })
        gap()

        val play = FrameLayout(this).apply { clipChildren = false }
        ring = View(this).apply { background = round(SKY, 135f); alpha = 0f; scaleX = size / 270; scaleY = size / 270 }
        play.addView(ring, FrameLayout.LayoutParams(dp(270f), dp(270f), Gravity.CENTER))
        button = text("", 30f, NIGHT, 600).apply {
            background = round(SKY, 80f)
            elevation = dp(10f).toFloat()
            setOnTouchListener { v, e ->
                val to = when (e.action) { MotionEvent.ACTION_DOWN -> 0.94f; MotionEvent.ACTION_UP, MotionEvent.ACTION_CANCEL -> 1f; else -> v.scaleX }
                v.animate().scaleX(to).scaleY(to).setDuration(120)
                false
            }
            setOnClickListener { playing = !playing; plan(); show() }
        }
        play.addView(button, FrameLayout.LayoutParams(dp(160f), dp(160f), Gravity.CENTER))
        page.addView(play, LinearLayout.LayoutParams(wide, dp(280f)))
        gap()

        page.addView(SeekBar(this).apply {
            max = 1000
            progress = 450
            progressTintList = ColorStateList.valueOf(SKY)
            thumbTintList = ColorStateList.valueOf(Color.WHITE)
            setOnSeekBarChangeListener(object : SeekBar.OnSeekBarChangeListener {
                override fun onProgressChanged(bar: SeekBar, to: Int, byHand: Boolean) { amount = to / 1000f; show() }
                override fun onStartTrackingTouch(bar: SeekBar) {}
                override fun onStopTrackingTouch(bar: SeekBar) {}
            })
        }, LinearLayout.LayoutParams(wide, dp(34f)))

        val row = LinearLayout(this).apply { gravity = Gravity.CENTER }
        for (m in TIMES) {
            val chip = text(if (m == 0) "No timer" else "$m min", 15f, MIST, 500).apply {
                setPadding(dp(14f), dp(10f), dp(14f), dp(10f))
                maxLines = 1
                setOnClickListener { minutes = m; plan(); show() }
            }
            chips += chip
            row.addView(chip, LinearLayout.LayoutParams(fit, fit).apply { if (m > 0) leftMargin = dp(10f) })
        }
        page.addView(row, LinearLayout.LayoutParams(wide, fit).apply { topMargin = dp(28f) })
        show()
        setContentView(page)
    }

    private companion object { val TIMES = intArrayOf(0, 15, 30, 60) }
}
