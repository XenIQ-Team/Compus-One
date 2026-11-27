# CAMPUS ONE R8 / ProGuard Release Rules

# Preserve line numbers & sources cleanly in diagnostic stack traces
-keepattributes SourceFile,LineNumberTable
-renamesourcefileattribute SourceFile

# Required generic signatures & annotations for Retrofit 2 + kotlinx.serialization + Hilt
-keepattributes Signature,InnerClasses,EnclosingMethod
-keepattributes RuntimeVisibleAnnotations,RuntimeVisibleParameterAnnotations,AnnotationDefault

# Retrofit service interfaces and method return types
-keep,allowobfuscation,allowshrinking interface retrofit2.Call
-keep,allowobfuscation,allowshrinking class retrofit2.Response
-keep,allowobfuscation,allowshrinking class kotlin.coroutines.Continuation
-keep interface com.campusone.android.core.network.CampusApiService { *; }
-keep interface com.campusone.android.core.network.SystemApiService { *; }

# Keep kotlinx.serialization DTOs, companions, and generated $$serializer classes
-keepclassmembers class com.campusone.android.** {
    *** Companion;
}
-keepclasseswithmembers class com.campusone.android.** {
    kotlinx.serialization.KSerializer serializer(...);
}
-keep @kotlinx.serialization.Serializable class com.campusone.android.** { *; }
-keep class com.campusone.android.**$$serializer { *; }

# Keep Android entrypoints & Hilt components
-keep class com.campusone.android.CampusOneApp { *; }
-keep class com.campusone.android.MainActivity { *; }
-keep class * extends androidx.lifecycle.ViewModel {
    <init>(...);
}

# OkHttp / Conscrypt optional platform reflection warnings
-dontwarn okhttp3.**
-dontwarn okio.**
-dontwarn javax.annotation.**
-dontwarn org.conscrypt.**
-dontwarn org.bouncycastle.**
-dontwarn org.openjsse.**
