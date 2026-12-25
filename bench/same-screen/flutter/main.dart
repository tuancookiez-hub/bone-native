import 'dart:async';
import 'package:flutter/material.dart';

void main() => runApp(const MaterialApp(debugShowCheckedModeBanner: false, home: Rain()));

String weather(double a) => a < 0.2 ? 'a drizzle' : a < 0.45 ? 'light rain' : a < 0.7 ? 'steady rain' : a < 0.9 ? 'heavy rain' : 'a storm';

class Rain extends StatefulWidget {
  const Rain({super.key});
  @override
  State<Rain> createState() => _RainState();
}

class _RainState extends State<Rain> {
  static const night = Color(0xFF0B1020), sky = Color(0xFF6C9BFF), mist = Color(0xFF9DB0D8);
  bool playing = false;
  double amount = 0.45;
  int minutes = 0;
  Timer? timer;

  void plan() {
    timer?.cancel();
    if (playing && minutes > 0) timer = Timer(Duration(minutes: minutes), () => setState(() { playing = false; minutes = 0; }));
  }

  @override
  Widget build(BuildContext context) {
    final ring = playing ? 200 + 70 * amount : 168.0;
    return Scaffold(
      body: Container(
        decoration: const BoxDecoration(gradient: LinearGradient(begin: Alignment.topCenter, end: Alignment.bottomCenter, colors: [night, Color(0xFF1B2B55)])),
        padding: const EdgeInsets.fromLTRB(32, 134, 32, 66),
        child: Column(mainAxisAlignment: MainAxisAlignment.spaceBetween, children: [
          Column(children: [
            const Text('Rain', style: TextStyle(fontSize: 54, fontWeight: FontWeight.bold, color: Colors.white)),
            Text(weather(amount), style: const TextStyle(fontSize: 19, color: mist)),
          ]),
          SizedBox(height: 280, child: Center(child: AnimatedContainer(
            duration: const Duration(milliseconds: 400), curve: Curves.easeOutBack, width: ring, height: ring, alignment: Alignment.center,
            decoration: BoxDecoration(shape: BoxShape.circle, color: sky.withValues(alpha: playing ? 0.35 : 0)),
            child: GestureDetector(onTap: () => setState(() { playing = !playing; plan(); }), child: Container(
              width: 160, height: 160, alignment: Alignment.center,
              decoration: const BoxDecoration(shape: BoxShape.circle, color: sky, boxShadow: [BoxShadow(color: Color(0x59000000), blurRadius: 30, offset: Offset(0, 10))]),
              child: Text(playing ? 'Pause' : 'Play', style: const TextStyle(fontSize: 30, fontWeight: FontWeight.w600, color: night)))),
          ))),
          Column(children: [
            Slider(value: amount, activeColor: sky, onChanged: (v) => setState(() => amount = v)),
            const SizedBox(height: 28),
            Wrap(spacing: 10, children: [for (final m in [0, 15, 30, 60]) GestureDetector(
              onTap: () => setState(() { minutes = m; plan(); }),
              child: Container(
                padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
                decoration: BoxDecoration(borderRadius: BorderRadius.circular(18), color: minutes == m ? Colors.white : const Color(0x1FFFFFFF)),
                child: Text(m == 0 ? 'No timer' : '$m min', style: TextStyle(fontSize: 14, color: minutes == m ? night : mist))))]),
          ]),
        ]),
      ),
    );
  }
}
