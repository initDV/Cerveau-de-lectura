plugins {
    id("com.android.library")
    id("org.jetbrains.kotlin.android")
}

android {
    namespace = "org.lectura.cerveau.core"
    compileSdk = 35
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions { jvmTarget = "17" }
    defaultConfig { minSdk = 24 }
    testOptions { unitTests.isReturnDefaultValues = true }
}

dependencies {
    implementation("com.microsoft.onnxruntime:onnxruntime-android:1.22.0")
    implementation("ai.djl.huggingface:tokenizers:0.34.0")
    implementation("ai.djl.android:tokenizer-native:0.33.0")
    testImplementation("junit:junit:4.13.2")
}
