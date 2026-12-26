// What the app and its extension both know. Both halves are built with this file.
import AlarmKit
import AppIntents

/// The alarm carries nothing of its own, but AlarmKit wants a type, and the same one in both halves.
@available(iOS 26.0, *) struct BoneWake: AlarmMetadata {}

/// "Turn off" while the alarm waits to ring again. iOS runs it inside the app.
struct BoneAlarmOff: LiveActivityIntent {
    static let title: LocalizedStringResource = "Turn the alarm off"
    static let isDiscoverable = false

    func perform() async throws -> some IntentResult {
        await BoneSide.alarmOff()
        return .result()
    }
}
