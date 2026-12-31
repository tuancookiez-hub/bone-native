"use strict";
// The phones of `bone dev --browser`, for both of its pages. Points, as the app sees them: width, height, density, what the system covers at the top and at
// the bottom, how round the corners of the screen are, and what is cut out of it at the top: kind, width, height, distance from the edge.
// iPhones: measured on Apple's simulator with iOS 27, https://safearea.info, looked up on 1 January 2027. Apple does not tell the corners of the models with a
// notch, so those have the 47 of the iPhone 16e. Android phones: the size and density are those of the maker, the edges are a guess except for the Pixel 8.
const ISLAND = (top, w = 125) => ["island", w, 37, top], NOTCH = ["notch", 161, 34, 0], HOLE = top => ["hole", 24, 24, top];
const PHONES = [
  ["iphone-18-pro-max", "iPhone 18 Pro Max", 440, 956, 3, 62, 34, 62, ISLAND(14, 95)], ["iphone-18-pro", "iPhone 18 Pro", 402, 874, 3, 62, 34, 62, ISLAND(14, 95)],
  ["iphone-17-pro-max", "iPhone 17 Pro Max", 440, 956, 3, 62, 34, 62, ISLAND(14)], ["iphone-17", "iPhone 17, 17 Pro", 402, 874, 3, 62, 34, 62, ISLAND(14)],
  ["iphone-air", "iPhone Air", 420, 912, 3, 68, 34, 62, ISLAND(20)], ["iphone-17e", "iPhone 17e, 16e", 390, 844, 3, 47, 34, 47, NOTCH],
  ["iphone-16-pro", "iPhone 16 Pro", 402, 874, 3, 62, 34, 62, ISLAND(14)], ["iphone-16-plus", "iPhone 16 Plus", 430, 932, 3, 59, 34, 55, ISLAND(11)],
  ["iphone-16", "iPhone 16", 393, 852, 3, 59, 34, 55, ISLAND(11)],
  ["iphone-15-pro-max", "iPhone 15 Pro Max", 430, 932, 3, 59, 34, 55, ISLAND(11)], ["iphone-15", "iPhone 15, 15 Pro", 393, 852, 3, 59, 34, 55, ISLAND(11)],
  ["iphone-14-pro", "iPhone 14 Pro", 393, 852, 3, 59, 34, 55, ISLAND(11)], ["iphone-14", "iPhone 14", 390, 844, 3, 47, 34, 47, NOTCH],
  ["iphone-13-pro-max", "iPhone 13 Pro Max", 428, 926, 3, 47, 34, 47, NOTCH], ["iphone-13", "iPhone 13, 13 Pro", 390, 844, 3, 47, 34, 47, NOTCH],
  ["iphone-13-mini", "iPhone 13 mini", 375, 812, 3, 50, 34, 44, ["notch", 174, 37, 0]], ["iphone-se", "iPhone SE", 375, 667, 2, 20, 0, 0, null],
  ["ipad", "iPad, 820 x 1180", 820, 1180, 2, 32, 20, 25, null],
  ["pixel-10", "Pixel 10", 412, 923, 2.625, 50, 24, 40, HOLE(13), true], ["pixel-10-pro", "Pixel 10 Pro", 427, 952, 3, 50, 24, 40, HOLE(13), true],
  ["pixel-8", "Pixel 8", 412, 915, 2.625, 50, 24, 40, HOLE(13), true], ["galaxy-s25", "Galaxy S25", 360, 780, 3, 32, 24, 30, HOLE(7), true],
  ["android-small", "Android, small", 360, 640, 2, 24, 48, 4, null, true], ["android-tablet", "Android tablet", 800, 1280, 2, 24, 32, 16, null, true],
].map(([id, name, w, h, scale, top, bottom, round, cut, android = false]) => ({ id, name, w, h, scale, top, bottom, round, cut, android }));
const phoneOf = id => PHONES.find(p => p.id === id) || PHONES.find(p => p.id === "iphone-17");
const LETTERS = [["small", 0.85], ["usual", 1], ["large", 1.3], ["larger", 1.6], ["largest", 2]];
