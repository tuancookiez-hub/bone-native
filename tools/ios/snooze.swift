// The alarm between two rings, on the lock screen and in the Dynamic Island. Without this extension iOS allows no snoozing. The ringing
// itself is drawn by iOS. It is built for iOS 26, so an older iPhone leaves it alone.
import ActivityKit
import AlarmKit
import AppIntents
import SwiftUI
import WidgetKit

/// The button belongs to the app. This half only has to know that it exists.
enum BoneSide {
    static func alarmOff() async {}
}

/// Until it rings again. It counts by itself.
private struct Until: View {
    let state: AlarmPresentationState
    var body: some View {
        if case let .countdown(it) = state.mode, it.fireDate > .now {
            Text(timerInterval: Date.now...it.fireDate, countsDown: true).monospacedDigit()
        } else { Image(systemName: "alarm.fill") }
    }
}

private struct Off: View {
    let color: Color
    var body: some View {
        Button(intent: BoneAlarmOff()) { Text("Turn off").font(.system(size: 15, weight: .semibold)).padding(.horizontal, 6) }
            .buttonStyle(.borderedProminent).buttonBorderShape(.capsule).tint(color)
    }
}

struct SnoozeActivity: Widget {
    var body: some WidgetConfiguration {
        ActivityConfiguration(for: AlarmAttributes<BoneWake>.self) { context in
            HStack(spacing: 14) {
                Image(systemName: "alarm.fill").font(.system(size: 28)).foregroundStyle(context.attributes.tintColor)
                VStack(alignment: .leading, spacing: 1) {
                    Text("Snoozing").font(.system(size: 14)).foregroundStyle(.secondary)
                    Until(state: context.state).multilineTextAlignment(.leading).font(.system(size: 28, weight: .semibold))
                }
                Spacer(minLength: 8)
                Off(color: context.attributes.tintColor)
            }
            .padding(16)
        } dynamicIsland: { context in
            let color = context.attributes.tintColor
            return DynamicIsland {
                DynamicIslandExpandedRegion(.leading) { Image(systemName: "alarm.fill").font(.system(size: 26)).foregroundStyle(color).padding(.leading, 4) }
                DynamicIslandExpandedRegion(.trailing) { Off(color: color).padding(.trailing, 4) }
                DynamicIslandExpandedRegion(.bottom) {
                    HStack {
                        Text("Snoozing")
                        Spacer()
                        Until(state: context.state).multilineTextAlignment(.trailing).frame(maxWidth: 110, alignment: .trailing)
                    }
                    .font(.system(size: 17, weight: .semibold)).padding(.horizontal, 6)
                }
            } compactLeading: {
                Image(systemName: "alarm.fill").foregroundStyle(color)
            } compactTrailing: {
                Until(state: context.state).font(.system(size: 14, weight: .semibold)).foregroundStyle(color).multilineTextAlignment(.trailing).frame(width: 42)
            } minimal: {
                Image(systemName: "alarm.fill").foregroundStyle(color)
            }
            .keylineTint(color)
        }
    }
}

@main struct BoneAlarmWidgets: WidgetBundle {
    var body: some Widget { SnoozeActivity() }
}
