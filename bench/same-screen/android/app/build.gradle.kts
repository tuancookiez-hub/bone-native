plugins { id("com.android.application") }

android {
    namespace = "app.tuandev.ktrain"
    compileSdk = 36
    defaultConfig { applicationId = "app.tuandev.ktrain"; minSdk = 28; targetSdk = 36; versionCode = 1; versionName = "0.1" }
    buildTypes {
        release {
            isMinifyEnabled = true
            isShrinkResources = true
            proguardFiles(getDefaultProguardFile("proguard-android-optimize.txt"))
            signingConfig = signingConfigs.getByName("debug")
        }
    }
}
