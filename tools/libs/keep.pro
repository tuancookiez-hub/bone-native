# What Blood calls by name in Google's libraries. Everything else that nobody calls is left out of the app.
# The names stay as they are: a crash can be read, and nothing that looks for a class by its name is surprised.
-dontobfuscate
-dontwarn **
-keepattributes *Annotation*,Signature,InnerClasses,EnclosingMethod
-keep class com.android.billingclient.api.* { public *; }
-keep class com.google.firebase.messaging.FirebaseMessaging { public *; }
-keep class com.google.firebase.messaging.FirebaseMessagingService { public *; protected *; }
-keep class com.google.firebase.messaging.RemoteMessage { public *; }
-keep class com.google.firebase.messaging.RemoteMessage$Notification { public *; }
-keep class com.google.android.gms.tasks.Task { public *; }
-keep interface com.google.android.gms.tasks.OnCompleteListener { *; }
