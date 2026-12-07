plugins { id("com.android.application") }
android {
    namespace = "com.optima.mobile"
    compileSdk = 35
    defaultConfig {
        applicationId = "com.optima.mobile"
        minSdk = 26
        targetSdk = 35
        versionCode = 1
        versionName = "0.1.0"
    }
    buildTypes { getByName("debug") { manifestPlaceholders["allowCleartext"] = "true" }
        getByName("release") { manifestPlaceholders["allowCleartext"] = "false" } }
}
