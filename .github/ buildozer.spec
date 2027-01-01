[app]
title = Yahya Media NW
package.name = yahyamedia
package.domain = org.yahya
source.dir = .
source.include_exts = py,png,jpg,kv,atlas,json
version = 0.4
requirements = python3,kivy,pyjnius
orientation = portrait
fullscreen = 0
android.permissions = INTERNET,ACCESS_NETWORK_STATE,ACCESS_WIFI_STATE,CHANGE_WIFI_STATE,ACCESS_FINE_LOCATION,NEARBY_WIFI_DEVICES,FOREGROUND_SERVICE,POST_NOTIFICATIONS,READ_MEDIA_IMAGES,READ_MEDIA_VIDEO,CAMERA,RECORD_AUDIO
android.api = 33
android.minapi = 21
android.archs = arm64-v8a, armeabi-v7a

[buildozer]
log_level = 2
warn_on_root = 1