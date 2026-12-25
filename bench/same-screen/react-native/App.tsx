import React, {useEffect, useRef, useState} from 'react';
import {Animated, Pressable, StatusBar, StyleSheet, Text, View} from 'react-native';

const weather = (a: number) =>
  a < 0.2 ? 'a drizzle' : a < 0.45 ? 'light rain' : a < 0.7 ? 'steady rain' : a < 0.9 ? 'heavy rain' : 'a storm';

// The usual add-on, @react-native-community/slider, has no Swift Package Manager support yet, so this one is JavaScript.
function Slider({value, onChange}: {value: number; onChange: (v: number) => void}) {
  const [width, setWidth] = useState(1);
  const move = (e: {nativeEvent: {locationX: number}}) => onChange(Math.min(1, Math.max(0, e.nativeEvent.locationX / width)));
  return (
    <View style={s.slider} accessibilityLabel="amount" accessible onLayout={e => setWidth(e.nativeEvent.layout.width)}
      onStartShouldSetResponder={() => true} onMoveShouldSetResponder={() => true} onResponderGrant={move} onResponderMove={move}>
      <View pointerEvents="none" style={s.track} />
      <View pointerEvents="none" style={[s.track, {width: value * width, backgroundColor: '#6C9BFF'}]} />
      <View pointerEvents="none" style={[s.thumb, {left: value * (width - 38)}]} />
    </View>
  );
}

export default function App() {
  const [playing, setPlaying] = useState(false);
  const [amount, setAmount] = useState(0.45);
  const [minutes, setMinutes] = useState(0);
  const ring = useRef(new Animated.Value(168)).current;
  const glow = useRef(new Animated.Value(0)).current;
  useEffect(() => {
    Animated.spring(ring, {toValue: playing ? 200 + 70 * amount : 168, useNativeDriver: false}).start();
    Animated.spring(glow, {toValue: playing ? 0.35 : 0, useNativeDriver: false}).start();
  }, [playing, amount, ring, glow]);
  useEffect(() => {
    if (!playing || minutes === 0) return;
    const t = setTimeout(() => { setPlaying(false); setMinutes(0); }, minutes * 60000);
    return () => clearTimeout(t);
  }, [playing, minutes]);
  return (
    <View style={s.page}>
      <StatusBar barStyle="light-content" />
      <View style={s.words}>
        <Text style={s.title}>Rain</Text>
        <Text style={s.weather}>{weather(amount)}</Text>
      </View>
      <View style={s.play}>
        <Animated.View style={[s.ring, {width: ring, height: ring, opacity: glow}]} />
        <Pressable style={({pressed}) => [s.button, pressed && {transform: [{scale: 0.94}]}]} onPress={() => setPlaying(!playing)}>
          <Text style={s.label}>{playing ? 'Pause' : 'Play'}</Text>
        </Pressable>
      </View>
      <View style={{gap: 28}}>
        <Slider value={amount} onChange={setAmount} />
        <View style={s.row}>
          {[0, 15, 30, 60].map(m => (
            <Pressable key={m} onPress={() => setMinutes(m)} style={[s.chip, minutes === m && {backgroundColor: 'white'}]}>
              <Text style={[s.chipText, minutes === m && {color: '#0B1020'}]}>{m === 0 ? 'No timer' : `${m} min`}</Text>
            </Pressable>
          ))}
        </View>
      </View>
    </View>
  );
}

const s = StyleSheet.create({
  page: {flex: 1, backgroundColor: '#0B1020', experimental_backgroundImage: 'linear-gradient(180deg, #0B1020, #1B2B55)', paddingHorizontal: 32, paddingTop: 134, paddingBottom: 66, justifyContent: 'space-between'},
  words: {gap: 8, alignItems: 'center'},
  title: {fontSize: 54, fontWeight: 'bold', color: 'white'},
  weather: {fontSize: 19, color: '#9DB0D8'},
  play: {height: 280, alignItems: 'center', justifyContent: 'center'},
  ring: {position: 'absolute', borderRadius: 200, backgroundColor: '#6C9BFF'},
  button: {width: 160, height: 160, borderRadius: 80, backgroundColor: '#6C9BFF', alignItems: 'center', justifyContent: 'center', shadowColor: 'black', shadowOpacity: 0.35, shadowRadius: 15, shadowOffset: {width: 0, height: 10}},
  label: {fontSize: 30, fontWeight: '600', color: '#0B1020'},
  slider: {height: 34, justifyContent: 'center'},
  track: {position: 'absolute', height: 6, width: '100%', borderRadius: 3, backgroundColor: 'rgba(0,0,0,0.2)'},
  thumb: {position: 'absolute', width: 38, height: 24, borderRadius: 12, backgroundColor: 'white'},
  row: {flexDirection: 'row', gap: 10, justifyContent: 'center'},
  chip: {paddingHorizontal: 16, paddingVertical: 10, borderRadius: 18, backgroundColor: 'rgba(255,255,255,0.12)'},
  chipText: {fontSize: 15, fontWeight: '500', color: '#9DB0D8'},
});
