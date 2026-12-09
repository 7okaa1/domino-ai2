[app]

# (required) Application name as it appears on the device.
title = Domino Egyptian Edition

# (required) Package name — must be all lowercase, dots only, no hyphens.
# Convention: org.<yourname>.<appname>
package.name = dominoai
package.domain = org

# (required) Path to the main Python file that boots the app.
source.dir = .
source.include_exts = py,png,jpg,jpeg,ttf,otf,wav,ogg,mp3,json

# (required) App version. Bump this number for every new APK you publish.
version = 1.0.0

# -----------------------------------------------------------------------------
# Python / build toolchain
# -----------------------------------------------------------------------------
# Buildozer will download its own copy of CPython 3.11 and build it for
# Android. Pygame-CE (pygame-ce) ships prebuilt wheels for Android, so it does
# not need to be compiled from source.
# NOTE: cython added because p4a needs it at build time.
requirements = python3==3.11.6,pygame-ce==2.5.8,setuptools,cython==0.29.36
# pygame-ce is a drop-in replacement for pygame — `import pygame` still works.

# -----------------------------------------------------------------------------
# Android / manifest
# -----------------------------------------------------------------------------
# Landscape only — the game is designed for 1280x720 landscape.
orientation = landscape

# Fullscreen on the device (hides the status / navigation bars).
fullscreen = 1

# Target Android API. 31 = Android 12 (works on ~99% of devices today).
android.api = 31
android.minapi = 21
android.ndk = 25b
android.build_tools = 30.0.3
android.accept_sdk_license = True
# arm64-v8a only for faster first builds. Add armeabi-v7a back when you are
# ready to support older 32-bit devices.
android.archs = arm64-v8a

# Permissions — none beyond the default. The game does not use the network,
# camera, microphone, storage, or location. Keep it minimal so the APK can be
# uploaded to the Play Store without a privacy policy.
android.permissions =

# -----------------------------------------------------------------------------
# Build quality
# -----------------------------------------------------------------------------
# debug APK: signed with a generated debug key. For Play Store you need a
# release build signed with your own key (see the "release" recipe in the
# GitHub Actions workflow).
build_type = debug

# Logcat is useful when something goes wrong on the device; keep it on while
# developing, turn it off for the final Play Store build.
android.logcat = *:S python:V

# -----------------------------------------------------------------------------
# Icons and splash (optional)
# -----------------------------------------------------------------------------
# Drop a 512x512 icon.png next to buildozer.spec and uncomment to use it.
# icon.filename = %(source.dir)s/icon.png
# presplash.filename = %(source.dir)s/presplash.png

# -----------------------------------------------------------------------------
# Advanced
# -----------------------------------------------------------------------------
# Don't copy the whole repo into the APK — only what we list above.
# include_recursion = 1   (default)

# p4a (python-for-Android) branch — keep default unless you know what you're doing.
# p4a.branch = master

# -----------------------------------------------------------------------------
# CI / GitHub Actions tweaks
# -----------------------------------------------------------------------------
# Speeds up rebuilds a lot. Buildozer keeps the previous build under .buildozer
# and only recompiles what changed. On CI we start fresh every run, but keeping
# this on does not hurt.
buildozer_cmd = android debug

# Make sure the build does not hang waiting for user input on license prompts.
android.release_artifact =
