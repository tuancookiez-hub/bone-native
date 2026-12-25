import SwiftUI

func weather(_ a: Double) -> String { a < 0.2 ? "a drizzle" : a < 0.45 ? "light rain" : a < 0.7 ? "steady rain" : a < 0.9 ? "heavy rain" : "a storm" }
let night = Color(red: 0.043, green: 0.063, blue: 0.125), deep = Color(red: 0.106, green: 0.169, blue: 0.333)
let sky = Color(red: 0.424, green: 0.608, blue: 1), mist = Color(red: 0.616, green: 0.69, blue: 0.847)

struct Press: ButtonStyle { func makeBody(configuration c: Configuration) -> some View { c.label.scaleEffect(c.isPressed ? 0.94 : 1).animation(.spring, value: c.isPressed) } }

struct Rain: View {
    @State var playing = false
    @State var amount = 0.45
    @State var minutes = 0
    var body: some View {
        VStack {
            VStack(spacing: 8) {
                Text("Rain").font(.system(size: 54, weight: .bold, design: .rounded)).foregroundStyle(.white)
                Text(weather(amount)).font(.system(size: 19)).foregroundStyle(mist)
            }
            Spacer()
            ZStack {
                Circle().fill(sky.opacity(playing ? 0.35 : 0)).frame(width: playing ? 200 + 70 * amount : 168)
                Button { playing.toggle() } label: {
                    Text(playing ? "Pause" : "Play").font(.system(size: 30, weight: .semibold, design: .rounded)).foregroundStyle(night)
                        .frame(width: 160, height: 160).background(sky, in: Circle()).shadow(color: .black.opacity(0.35), radius: 15, y: 10)
                }.buttonStyle(Press())
            }.frame(height: 280).animation(.bouncy, value: playing).animation(.bouncy, value: amount)
            Spacer()
            Slider(value: $amount).tint(sky)
            HStack(spacing: 10) {
                ForEach([0, 15, 30, 60], id: \.self) { m in
                    Button { minutes = m } label: {
                        Text(m == 0 ? "No timer" : "\(m) min").font(.system(size: 15, weight: .medium)).fixedSize().foregroundStyle(minutes == m ? night : mist)
                            .padding(.horizontal, 16).padding(.vertical, 10).background(minutes == m ? .white : .white.opacity(0.12), in: Capsule())
                    }
                }
            }.padding(.top, 28)
        }
        .padding(.horizontal, 32).padding(.vertical, 72)
        .frame(maxWidth: .infinity, maxHeight: .infinity)
        .background(LinearGradient(colors: [night, deep], startPoint: .top, endPoint: .bottom).ignoresSafeArea())
        .task(id: playing ? minutes : 0) {
            guard playing, minutes > 0 else { return }
            try? await Task.sleep(for: .seconds(minutes * 60))
            if !Task.isCancelled { playing = false; minutes = 0 }
        }
    }
}

@main struct RainApp: App { var body: some Scene { WindowGroup { Rain().preferredColorScheme(.dark) } } }
