// The alarm of the iPhone, through AlarmKit (iOS 26): iOS rings it by itself, also when the app is closed and the phone is silent. One at a
// time. Apple offers it to Swift only, so this is the one part of Bone Native that is not Blood, and only an app with `BoneAlarm` in its
// Info.plist gets it, see alarm.sh. bone/wake.blood calls the class `BoneAlarm`.
import ActivityKit
import AlarmKit
import AppIntents
import SwiftUI
import UIKit

@objc(BoneAlarm) final class BoneAlarm: NSObject {
    /// `set` with [hour, minute, title], `off`, or `ready` once the app has a page. The answer comes as news. False: this iPhone has no alarm.
    @objc(alarm:args:) static func call(_ method: String, args: String) -> Bool {
        MainActor.assumeIsolated {
            guard #available(iOS 26.0, *) else { return false }
            switch method {
            case "ready": BoneWaking.begin()
            case "off": BoneWaking.want(.off)
            case "set":
                guard let a = try? JSONSerialization.jsonObject(with: Data(args.utf8)) as? [Any], a.count == 3,
                      let hour = a[0] as? Int, let minute = a[1] as? Int, let title = a[2] as? String,
                      0..<24 ~= hour, 0..<60 ~= minute else { BoneSide.say("alarm failed"); return true }
                BoneWaking.want(.set(hour, minute, title))
            default: return false
            }
            return true
        }
    }
}

/// The way to the Blood side.
@MainActor enum BoneSide {
    /// Whether the app has a page that hears news. iOS also starts the app for a button of the alarm, without one.
    static var listens = false

    static func say(_ text: String) {
        if listens { NotificationCenter.default.post(name: Notification.Name("BoneNews"), object: text as NSString) }
    }

    static func alarmOff() async {
        if #available(iOS 26.0, *) { await BoneWaking.off() }
    }
}

/// What the app hears: "alarm set" only once iOS itself lists the alarm. "alarm failed": nothing has changed, so an older alarm still rings.
@available(iOS 26.0, *) @MainActor enum BoneWaking {
    enum Wish { case set(Int, Int, String), off }

    private static let again: TimeInterval = 9 * 60
    private static let key = "bone.alarm.id"
    private static var wish: Wish?
    private static var busy = false
    /// The alarm that counts, and how it was when we last looked.
    private static var before: Alarm.State?
    private static var mine: UUID? {
        get { UserDefaults.standard.string(forKey: key).flatMap(UUID.init) }
        set { UserDefaults.standard.set(newValue?.uuidString, forKey: key) }
    }

    /// Says how things stand, because the alarm may have rung or been taken away while the app was closed.
    static func begin() {
        let phone = AlarmManager.shared
        let first = !BoneSide.listens
        BoneSide.listens = true
        if let all = try? phone.alarms {
            let keep = all.first { $0.id == mine } ?? all.last
            for other in all where other.id != keep?.id { remove(other) }
            let had = mine != nil
            mine = keep?.id
            before = keep?.state
            if had && phone.authorizationState == .denied { BoneSide.say("alarm denied") }
            else if let keep { BoneSide.say(keep.state == .alerting ? "alarm rings" : "alarm set") }
            else { BoneSide.say("alarm off") }
        } else if mine != nil { BoneSide.say("alarm failed") }
        // New code in a development build comes here a second time.
        if !first { return }
        Task { for await all in phone.alarmUpdates { look(all) } }
        Task {
            for await may in phone.authorizationUpdates where may == .denied && mine != nil { BoneSide.say("alarm denied") }
        }
    }

    private static func look(_ all: [Alarm]) {
        guard let id = mine else { return }
        let now = all.first { $0.id == id }?.state
        if now == before { return }
        // This list may be older than the alarm, so ask again before calling it gone.
        if now == nil, (try? AlarmManager.shared.alarms.contains { $0.id == id }) != false { return }
        before = now
        switch now {
        case .alerting: BoneSide.say("alarm rings")
        // Snoozed: it is still there, and rings again.
        case .countdown: BoneSide.say("alarm set")
        case nil:
            mine = nil
            BoneSide.say("alarm stopped")
        default: break
        }
    }

    /// Only the newest wish counts.
    static func want(_ new: Wish) {
        wish = new
        if busy { return }
        busy = true
        let stay = UIApplication.shared.beginBackgroundTask()
        Task {
            while let next = wish {
                wish = nil
                switch next {
                case let .set(hour, minute, title): BoneSide.say(await set(hour, minute, title))
                case .off: await off()
                }
            }
            busy = false
            UIApplication.shared.endBackgroundTask(stay)
        }
    }

    /// `BoneAlarmColor` in the Info.plist, such as F0B060, or the blue of the phone.
    private static var color: Color {
        guard let text = Bundle.main.object(forInfoDictionaryKey: "BoneAlarmColor") as? String, text.count == 6, let n = UInt32(text, radix: 16) else { return .blue }
        return Color(red: Double(n >> 16 & 255) / 255, green: Double(n >> 8 & 255) / 255, blue: Double(n & 255) / 255)
    }

    /// The app's own sound is `assets/alarm.caf`, at most 30 seconds. Without one it is the sound of the phone's alarms.
    private static var sound: AlertConfiguration.AlertSound {
        Bundle.main.url(forResource: "alarm", withExtension: "caf") == nil ? .default : .named("alarm.caf")
    }

    private static func set(_ hour: Int, _ minute: Int, _ title: String) async -> String {
        let phone = AlarmManager.shared
        var may = phone.authorizationState
        if may == .notDetermined { may = (try? await phone.requestAuthorization()) ?? .notDetermined }
        if may != .authorized { return may == .denied ? "alarm denied" : "alarm failed" }
        // The next time the clock shows this, also after a flight or a change to summer time.
        let time = Alarm.Schedule.relative(.init(time: .init(hour: hour, minute: minute), repeats: .never))
        let id = UUID()
        let words = LocalizedStringResource(stringLiteral: title.isEmpty ? "Alarm" : title)
        let snooze = AlarmButton(text: "Snooze", textColor: .white, systemImageName: "zzz")
        let alert = if #available(iOS 26.1, *) {
            AlarmPresentation.Alert(title: words, secondaryButton: snooze, secondaryButtonBehavior: .countdown)
        } else {
            AlarmPresentation.Alert(title: words, stopButton: AlarmButton(text: "Stop", textColor: .white, systemImageName: "stop.fill"),
                                    secondaryButton: snooze, secondaryButtonBehavior: .countdown)
        }
        let looks = AlarmAttributes(presentation: AlarmPresentation(alert: alert, countdown: .init(title: "Snoozing")), metadata: BoneWake(), tintColor: color)
        do {
            _ = try await phone.schedule(id: id, configuration: .init(countdownDuration: .init(preAlert: nil, postAlert: again), schedule: time,
                                                                     attributes: looks, sound: sound))
        } catch {
            NSLog("bone alarm: %@", String(describing: error))
            return "alarm failed"
        }
        // Believe only iOS's own list.
        var there = false
        for _ in 0..<10 {
            there = (try? phone.alarms.contains { $0.id == id && $0.schedule == time }) ?? false
            if there { break }
            try? await Task.sleep(for: .milliseconds(100))
        }
        if !there {
            try? phone.cancel(id: id)
            return "alarm failed"
        }
        // Only now may the old one go.
        mine = id
        before = .scheduled
        for old in (try? phone.alarms) ?? [] where old.id != id { remove(old) }
        return "alarm set"
    }

    static func off() async {
        let phone = AlarmManager.shared
        let rang = before == .alerting
        mine = nil
        before = nil
        for old in (try? phone.alarms) ?? [] { remove(old) }
        for _ in 0..<10 {
            if let all = try? phone.alarms, all.isEmpty { BoneSide.say(rang ? "alarm stopped" : "alarm off"); return }
            try? await Task.sleep(for: .milliseconds(100))
        }
        let left = (try? phone.alarms)?.last
        mine = left?.id
        before = left?.state
        BoneSide.say("alarm failed")
    }

    private static func remove(_ old: Alarm) {
        if old.state == .alerting { try? AlarmManager.shared.stop(id: old.id) }
        try? AlarmManager.shared.cancel(id: old.id)
    }
}
